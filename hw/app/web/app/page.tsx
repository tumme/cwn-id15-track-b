import { redirect } from "next/navigation";
import { getSession } from "../lib/auth";

export default async function HomePage() {
  const user = await getSession();
  if (!user) redirect("/login");
  if (user.role === "staff") redirect("/submit");
  if (user.role === "reviewer") redirect("/results");
  if (user.role === "admin") redirect("/telemetry");
  redirect("/login");
}
