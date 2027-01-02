import type { Metadata } from "next";
import Link from "next/link";

// Keep this page in step with what the code stores. When a feature starts saving
// something new or sending data to another service, update it in the same change.

export const metadata: Metadata = {
  title: "Privacy",
  description: "What Cinner stores about you, where it is kept, and how to have it deleted.",
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-10">
      <h2 className="font-display text-xl text-foreground">{title}</h2>
      <div className="mt-3 space-y-3">{children}</div>
    </section>
  );
}

const LIST = "list-disc space-y-2 pl-5";
const LINK = "text-foreground underline underline-offset-2";

export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-16 max-sm:py-8 text-sm leading-relaxed text-muted sm:px-6">
      <h1 className="font-display text-3xl text-foreground">Privacy</h1>
      <p className="mt-3">Last updated January 2, 2027</p>
      <p className="mt-6">
        Cinner is a personal, non-commercial project. You can browse movies without an account. If
        you create one, Cinner stores what it needs to run your account and recommend movies. It
        shows no ads, uses no analytics trackers, and doesn&apos;t sell your data.
      </p>

      <Section title="What Cinner stores">
        <ul className={LIST}>
          <li>
            <strong className="text-foreground">Your account:</strong> username and password. No
            email address is needed. Supabase, the login service, handles the password and keeps it
            only in hashed form. Accounts made while Cinner still asked for an email address also
            have that address stored.
          </li>
          <li>
            <strong className="text-foreground">Your profile:</strong> your answers to the
            taste questions, which are all optional: movies you love, genres you enjoy or never want
            to see, eras, and languages. Movies you pick there are also added to your watched list,
            and the first five to your favorites. Older accounts may have answered a few different
            questions. You can also add a
            location and a link to a profile picture. The location is only the text you type. Cinner never fills it in for you.
          </li>
          <li>
            <strong className="text-foreground">Your movies:</strong> ratings, favorites, watched
            movies, and watchlist. Older accounts may also have Match % results and predicted
            ratings saved from before Cinner stopped storing them here.
          </li>
          <li>
            <strong className="text-foreground">Your activity while logged in:</strong> a dated
            history of movies you open, searches you make on the Movies page, Match % calculations,
            and changes to your ratings and lists. An entry stays in this history even if you later
            remove the rating or list item.
          </li>
          <li>
            <strong className="text-foreground">Feedback you send:</strong> your message, your email
            address if you enter one, and your account if you&apos;re logged in.
          </li>
        </ul>
        <p>
          Ratings, lists, and taste answers are used to work out your recommendations. Your
          ratings also count toward the average Cinner rating shown on a movie, without your name.
        </p>
      </Section>

      <Section title="Your country on movie pages">
        <p>
          Streaming services differ by country. Where a movie page shows where to watch a movie, it
          guesses your country from your IP address or browser language and doesn&apos;t store the
          guess. If you pick a country yourself, that choice is saved only in your browser.
        </p>
      </Section>

      <Section title="What stays in your browser">
        <p>
          Cinner uses your browser&apos;s storage to keep you logged in. Until you close the tab, it
          can also remember that the server is awake and the ID of your account. It doesn&apos;t use advertising or tracking cookies.
        </p>
      </Section>

      <Section title="Services Cinner relies on">
        <ul className={LIST}>
          <li>
            <strong className="text-foreground">Supabase</strong> holds the accounts and the
            database.
          </li>
          <li>
            <strong className="text-foreground">Vercel</strong> hosts the website, and{" "}
            <strong className="text-foreground">Render</strong> hosts the server behind it. Like most
            hosts, they can process technical details such as your IP address.
          </li>
          <li>
            <strong className="text-foreground">TMDB</strong> supplies movie data and posters. Your
            browser loads posters directly from TMDB, so TMDB can see your IP address. Cinner&apos;s
            server passes on the words you search for, without saying who searched.
          </li>
          <li>
            <strong className="text-foreground">OMDb</strong> supplies IMDb and Rotten Tomatoes
            ratings. It receives only the ID of a movie.
          </li>
        </ul>
        <p>These services may process data in countries other than yours.</p>
      </Section>

      <Section title="Changing or deleting your data">
        <p>
          You can change your taste answers, location, picture, ratings, and lists in Cinner at any time. Your data
          is otherwise kept until your account is deleted.
        </p>
        <p>
          To delete your account and its data, use <strong>Delete account</strong> at the bottom of
          your profile page. If you don&apos;t see it there, log in and ask through the{" "}
          <Link href="/feedback" className={LINK}>
            feedback form
          </Link>
          , since being logged in shows that the account is yours. Use the same form for any question
          about privacy.
        </p>
      </Section>
    </main>
  );
}
