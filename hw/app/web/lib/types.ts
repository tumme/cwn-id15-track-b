export type Role = "submitter" | "reviewer" | "admin";
export type ItemStatus = "QUEUED" | "PROCESSING" | "OK" | "WARN" | "ALERT" | "INVALID" | "ERROR";
export type FinalItemStatus = Exclude<ItemStatus, "QUEUED" | "PROCESSING">;
