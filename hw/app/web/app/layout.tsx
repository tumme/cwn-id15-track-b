import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getSession } from "@/lib/auth";
import { NavBar } from "./components/NavBar";
import "./globals.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "VoiceOfCustomer · ไฟฟ้าดีโฮม",
  description: "ระบบแยกอารมณ์ข้อความลูกค้าภาษาไทย",
};

function buildStampText(): string {
  const tag = (process.env.STUDENT_TAG || "hw-15b-msa8j5").trim();
  const mode = (process.env.AI_MODE || "mock").trim();
  const rawCommit = (process.env.GIT_COMMIT || "").trim();
  const commit = rawCommit ? rawCommit.slice(0, 7) : "unknown";
  const utcNow = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const gpuId = (process.env.GPU_INSTANCE_ID || "").trim();
  const gpuPart = mode === "gpu" || gpuId ? ` · modal ${gpuId || "none"}` : "";
  return `${tag} · ${mode} · ${commit} · ${utcNow}${gpuPart}`;
}

export default async function RootLayout({ children }: { children: ReactNode }) {
  const session = await getSession();
  const stamp = buildStampText();

  return (
    <html lang="th">
      <body>
        <div className="app-shell">
          <NavBar
            user={
              session
                ? { username: session.username, role: session.role, unit: session.unit }
                : null
            }
          />
          <main className="main-container">{children}</main>
          <footer className="build-footer" data-testid="build-stamp">
            {stamp}
          </footer>
        </div>
      </body>
    </html>
  );
}
