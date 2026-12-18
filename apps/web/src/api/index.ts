import { httpApi } from "./client";
import { mockApi } from "./mock";

export const MOCK = import.meta.env.MODE === "mock";
export const api = MOCK ? mockApi : httpApi;
export { ApiError } from "./client";
export type { Api, Me } from "./client";
