import type { Metadata } from "next";
import FeedbackForm from "@/components/FeedbackForm";

export const metadata: Metadata = {
  title: "Send feedback",
  description: "Tell us what works, what's broken, or what Cinner is missing.",
};

export default function FeedbackPage() {
  return (
    <main className="mx-auto w-full max-w-xl flex-1 px-4 py-16 max-sm:py-8 sm:px-6">
      <h1 className="font-display text-3xl text-foreground">Send feedback</h1>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Tell us what works, what&apos;s broken, or what Cinner is missing.
      </p>
      <FeedbackForm />
    </main>
  );
}
