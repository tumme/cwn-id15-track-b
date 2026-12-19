export const BUG_MODE = process.env.BUG_MODE === "1";

export const config = {
  aiMode: process.env.AI_MODE ?? "mock",
  aiBaseUrl: process.env.AI_BASE_URL ?? "http://nginx:8080",
  aiApiKey: process.env.AI_API_KEY ?? "mock-local-key",
  aiModel: process.env.AI_MODEL ?? "voc-lora",
  studentTag: process.env.STUDENT_TAG ?? "hw-15b-msa8j5",
  testApiEnabled: process.env.ENABLE_TEST_API === "1",
  testKey: process.env.TEST_KEY ?? "hw-test-key",
  sessionSecret: process.env.SESSION_SECRET ?? "local-development-session-secret-change-me",
  dispatchConcurrency: Math.max(1, Number.parseInt(process.env.DISPATCH_CONCURRENCY ?? "4", 10) || 4),
};
