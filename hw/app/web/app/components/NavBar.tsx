"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

type NavUser = {
  username: string;
  role: "submitter" | "reviewer" | "admin";
  unit: "U1" | "U2" | null;
};

const ROLE_LABELS: Record<NavUser["role"], string> = {
  submitter: "ผู้ส่งงาน",
  reviewer: "ผู้ตรวจทาน",
  admin: "ผู้ดูแลระบบ",
};

const UNIT_LABELS: Record<"U1" | "U2", string> = {
  U1: "ทีม Facebook (U1)",
  U2: "ทีม LINE (U2)",
};

export function NavBar({ user }: { user: NavUser | null }) {
  const pathname = usePathname();
  const [loggingOut, setLoggingOut] = useState(false);

  const links: Array<{ href: string; label: string }> = [];
  if (user?.role === "submitter") {
    links.push({ href: "/submit", label: "ส่งข้อความ" });
    links.push({ href: "/results", label: "ผลลัพธ์" });
  } else if (user?.role === "reviewer") {
    links.push({ href: "/results", label: "ผลลัพธ์" });
    links.push({ href: "/report", label: "รายงานรายวัน" });
  } else if (user?.role === "admin") {
    links.push({ href: "/telemetry", label: "สถานะระบบ" });
  }

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      window.location.assign("/login");
    }
  }

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand">
          <span className="brand-mark">VoC</span>
          <div>
            <div className="brand-title">VoiceOfCustomer</div>
            <div className="brand-sub">ระบบแยกอารมณ์ข้อความลูกค้า · ไฟฟ้าดีโฮม</div>
          </div>
        </div>

        {links.length > 0 && (
          <nav className="nav-links" aria-label="เมนูหลัก">
            {links.map((link) => {
              const active = pathname === link.href || pathname.startsWith(`${link.href}/`);
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  className={active ? "nav-link nav-link-active" : "nav-link"}
                >
                  {link.label}
                </Link>
              );
            })}
          </nav>
        )}

        <div className="user-bar">
          {user ? (
            <>
              <span className="user-chip">
                {user.username} · {user.unit ? UNIT_LABELS[user.unit] : ROLE_LABELS[user.role]}
              </span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleLogout}
                disabled={loggingOut}
              >
                {loggingOut ? "กำลังออก..." : "ออกจากระบบ"}
              </button>
            </>
          ) : (
            <Link href="/login" className="nav-link">
              เข้าสู่ระบบ
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
