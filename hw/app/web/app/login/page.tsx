"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "../../components/AppShell";

const QUICK = [
  { u: "staff1", role: "ผู้ส่งงาน · เขต U1" },
  { u: "staff2", role: "ผู้ส่งงาน · เขต U2" },
  { u: "reviewer1", role: "ผู้ตรวจทาน · ทุกเขต" },
  { u: "admin1", role: "ผู้ดูแลระบบ" },
];

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: any, creds?: any) {
    e?.preventDefault();
    const body = creds || { username, password };
    setError("");
    setLoading(true);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(data.error || "เข้าสู่ระบบไม่สำเร็จ");
        return;
      }
      const role = data.user?.role;
      if (role === "staff") router.push("/submit");
      else if (role === "reviewer") router.push("/results");
      else if (role === "admin") router.push("/telemetry");
      else router.push("/");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell narrow>
      <div className="login-wrap">
        <div className="page-head">
          <div>
            <small>ข้อ 2 · Track B · สิทธิ์การใช้งาน 3 บทบาท (G12)</small>
            <h1>เข้าสู่ระบบ VoiceOfCustomer</h1>
          </div>
        </div>

        <section className="tile login-card">
          <form onSubmit={onSubmit} style={{ display: "grid", gap: 14 }}>
            <label style={{ display: "grid", gap: 6, fontSize: 13 }}>
              ชื่อผู้ใช้
              <input
                data-testid="login-username"
                className="input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="staff1 / staff2 / reviewer1 / admin1"
                autoComplete="username"
                required
              />
            </label>
            <label style={{ display: "grid", gap: 6, fontSize: 13 }}>
              รหัสผ่าน
              <input
                data-testid="login-password"
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Hw-test-pass"
                autoComplete="current-password"
                required
              />
            </label>
            {error && (
              <div data-testid="login-error" className="err" style={{ margin: 0 }}>
                {error}
              </div>
            )}
            <button data-testid="login-submit" type="submit" className="go" disabled={loading}>
              <span>{loading ? "กำลังเข้าสู่ระบบ…" : "เข้าสู่ระบบ"}</span>
              <span className="arr">→</span>
            </button>
          </form>

          <div className="quick-login">
            <div className="ql-title">
              หรือเข้าด้วยบัญชีทดสอบ (รหัสผ่าน <code>Hw-test-pass</code>)
            </div>
            <div className="ql-grid">
              {QUICK.map((q) => (
                <button
                  key={q.u}
                  type="button"
                  className="ql-btn"
                  disabled={loading}
                  onClick={() => {
                    setUsername(q.u);
                    setPassword("Hw-test-pass");
                    onSubmit(null, { username: q.u, password: "Hw-test-pass" });
                  }}
                >
                  <b>{q.u}</b>
                  <small>{q.role}</small>
                </button>
              ))}
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
