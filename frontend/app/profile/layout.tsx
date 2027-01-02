import type { Metadata } from "next";

// A plain string here would drop the "Cinner:" prefix from the pages below /profile.
export const metadata: Metadata = { title: { default: "Profile", template: "Cinner: %s" } };

export default function ProfileLayout({ children }: { children: React.ReactNode }) {
  return children;
}
