import "./globals.css";

export const metadata = {
  title: "VoiceOfCustomer · ข้อ 2 (CWN ID15)",
  description: "1 บรรทัดต่อ 1 ข้อความ · ระบบจะแยกอารมณ์ (pos / neu / neg / q) และความมั่นใจอัตโนมัติ",
};

export default function RootLayout({ children }) {
  return (
    <html lang="th">
      <body>{children}</body>
    </html>
  );
}
