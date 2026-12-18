"""D-018 (4 Dec 2026): delete a tender for good, ask questions about a tender's documents, and company documents
uploaded as a whole folder, sorted into categories and linked to the tenders they serve.

- delete_tender(id): removes the tender and everything made from it (documents, parses, requirements, checklist,
  conflicts, compliance, tasks, decisions, history, job results, feedback on its items, chats). The original files
  are returned so the hub deletes those no other document shares. The audit trail is kept: it records that the
  tender was deleted, by whom and its title. The immutable tables allow a delete only inside this function.
- tender_chat: each question asked about a tender, with the answer and the passages it quotes.
- document.category, folder, valid_to, category_source: a company document's sorted place in the library.
- tender_library_link: which company documents were gathered for which tender.

Revision ID: 0013
"""
from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade():
    op.execute("""
CREATE OR REPLACE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  -- D-018: only delete_tender (run as the schema owner, never as tip_app) may remove immutable rows; never the audit trail.
  IF TG_OP = 'DELETE' AND TG_TABLE_NAME <> 'audit_event' AND current_user <> 'tip_app'
     AND current_setting('tip.deleting_tender', true) = 'on' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION 'E_IMMUTABLE: % rows cannot be changed or deleted', TG_TABLE_NAME USING ERRCODE = 'P0001';
END $$;

CREATE TABLE tender_chat (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  user_id uuid NOT NULL REFERENCES app_user(id),
  question text NOT NULL CHECK (char_length(question) BETWEEN 1 AND 2000),
  answer jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX tender_chat_tender ON tender_chat (tender_id, created_at);

ALTER TABLE document ADD COLUMN category text CHECK (char_length(category) <= 60),
                     ADD COLUMN folder text CHECK (char_length(folder) <= 500),
                     ADD COLUMN valid_to date,
                     ADD COLUMN category_source text CHECK (category_source IN ('rules', 'user'));

CREATE TABLE tender_library_link (
  tender_id uuid NOT NULL REFERENCES tender(id),
  document_id uuid NOT NULL REFERENCES document(id),
  organization_id uuid NOT NULL REFERENCES organization(id),
  linked_by uuid REFERENCES app_user(id),
  linked_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tender_id, document_id)
);

CREATE FUNCTION delete_tender(p_tender uuid) RETURNS SETOF text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE v_versions uuid[]; v_keys text[]; v_reqs uuid[];
BEGIN
  IF NOT EXISTS (SELECT 1 FROM tender WHERE id = p_tender AND organization_id = current_org()) THEN
    RAISE EXCEPTION 'E_NOT_FOUND: tender' USING ERRCODE = 'P0002';
  END IF;
  SELECT coalesce(array_agg(v.id), '{}') INTO v_versions FROM document_version v JOIN document d ON d.id = v.document_id
   WHERE d.tender_id = p_tender;
  SELECT coalesce(array_agg(DISTINCT v.storage_key), '{}') INTO v_keys FROM document_version v WHERE v.id = ANY(v_versions)
     AND NOT EXISTS (SELECT 1 FROM document_version o WHERE o.storage_key = v.storage_key AND NOT (o.id = ANY(v_versions)));
  SELECT coalesce(array_agg(id), '{}') INTO v_reqs FROM requirement WHERE tender_id = p_tender;
  PERFORM set_config('tip.deleting_tender', 'on', true);
  DELETE FROM regression_case WHERE document_version_id = ANY(v_versions)
     OR feedback_id IN (SELECT id FROM feedback WHERE target_id = ANY(v_reqs)
                         OR target_id IN (SELECT id FROM compliance_result WHERE tender_id = p_tender));
  DELETE FROM feedback_triage WHERE feedback_id IN (SELECT id FROM feedback WHERE target_id = ANY(v_reqs)
                         OR target_id IN (SELECT id FROM compliance_result WHERE tender_id = p_tender));
  DELETE FROM feedback WHERE target_id = ANY(v_reqs) OR target_id IN (SELECT id FROM compliance_result WHERE tender_id = p_tender);
  DELETE FROM amendment_link WHERE amendment_id IN (SELECT id FROM amendment WHERE tender_id = p_tender) OR requirement_id = ANY(v_reqs);
  DELETE FROM compliance_result WHERE tender_id = p_tender OR oem_document_version_id = ANY(v_versions);
  DELETE FROM evidence_ref WHERE document_version_id = ANY(v_versions) OR owner_id = ANY(v_reqs);
  DELETE FROM amendment WHERE tender_id = p_tender;
  DELETE FROM checklist_item WHERE tender_id = p_tender;
  DELETE FROM conflict WHERE tender_id = p_tender;
  DELETE FROM task_event WHERE task_id IN (SELECT id FROM task WHERE tender_id = p_tender);
  DELETE FROM task WHERE tender_id = p_tender;
  DELETE FROM requirement WHERE tender_id = p_tender;
  DELETE FROM decision WHERE tender_id = p_tender;
  DELETE FROM tender_transition WHERE tender_id = p_tender;
  DELETE FROM retention_request WHERE tender_id = p_tender;
  DELETE FROM job_result WHERE job_id IN (SELECT id FROM job WHERE tender_id = p_tender);
  DELETE FROM job WHERE tender_id = p_tender;
  DELETE FROM tender_chat WHERE tender_id = p_tender;
  DELETE FROM tender_library_link WHERE tender_id = p_tender;
  DELETE FROM document_summary WHERE document_version_id = ANY(v_versions);
  DELETE FROM canonical_document WHERE document_version_id = ANY(v_versions);
  DELETE FROM evidence_chunk WHERE document_version_id = ANY(v_versions);
  DELETE FROM document_version WHERE id = ANY(v_versions);
  DELETE FROM document WHERE tender_id = p_tender;
  DELETE FROM tender WHERE id = p_tender;
  PERFORM set_config('tip.deleting_tender', 'off', true);
  RETURN QUERY SELECT unnest(v_keys);
END $$;

ALTER TABLE tender_chat ENABLE ROW LEVEL SECURITY;
ALTER TABLE tender_library_link ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON tender_chat USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON tender_library_link USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT ON tender_chat TO tip_app;
    GRANT SELECT, INSERT, DELETE ON tender_library_link TO tip_app;
    GRANT UPDATE (category, folder, valid_to, category_source) ON document TO tip_app;
    GRANT EXECUTE ON FUNCTION delete_tender(uuid) TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("""
DROP FUNCTION delete_tender(uuid);
DROP TABLE tender_library_link;
DROP TABLE tender_chat;
ALTER TABLE document DROP COLUMN category, DROP COLUMN folder, DROP COLUMN valid_to, DROP COLUMN category_source;
CREATE OR REPLACE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'E_IMMUTABLE: % rows cannot be changed or deleted', TG_TABLE_NAME USING ERRCODE = 'P0001'; END $$;
""")
