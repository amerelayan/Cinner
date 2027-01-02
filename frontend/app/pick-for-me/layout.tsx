import type { Metadata } from "next";

export const metadata: Metadata = { title: "Pick for me" };

export default function PickForMeLayout({ children }: { children: React.ReactNode }) {
  return children;
}
