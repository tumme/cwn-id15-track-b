"use client";

import { useState, type FormEvent } from "react";

export default function LoginPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { error?: string; home?: string }
        | null;

      if (!response.ok) {
        setError(payload?.error || "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง");
        return;
      }

      window.location.assign(payload?.home || "/");
    } catch {
      setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้ กรุณาลองใหม่");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card card-narrow">
      <h1 className="page-title" style={{ marginBottom: 6 }}>
        เข้าสู่ระบบ
      </h1>
      <p className="page-desc" style={{ marginBottom: 20 }}>
        ลงชื่อเข้าใช้ด้วยบัญชีทีม Facebook, ทีม LINE, หัวหน้าทีม หรือผู้ดูแลระบบ
      </p>

      <form onSubmit={handleSubmit}>
        <div className="field">
          <label className="field-label" htmlFor="login-username">
            ชื่อผู้ใช้
          </label>
          <input
            id="login-username"
            data-testid="login-username"
            className="input"
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="เช่น staff1, staff2, reviewer1, admin1"
          />
        </div>

        <div className="field">
          <label className="field-label" htmlFor="login-password">
            รหัสผ่าน
          </label>
          <input
            id="login-password"
            data-testid="login-password"
            className="input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="กรอกรหัสผ่าน"
          />
        </div>

        {error && (
          <div className="alert-box alert-error" data-testid="login-error" role="alert">
            {error}
          </div>
        )}

        <button
          type="submit"
          data-testid="login-submit"
          className="btn btn-primary"
          style={{ width: "100%" }}
          disabled={submitting}
        >
          {submitting ? "กำลังเข้าสู่ระบบ..." : "เข้าสู่ระบบ"}
        </button>
      </form>
    </section>
  );
}
