import Link from "next/link";
import { ArrowRight, BookOpenCheck, FileCheck2, LockKeyhole } from "lucide-react";
import { PublicHeader } from "@/components/ui/PublicHeader";
import { Badge } from "@/components/ui/Badge";

const sampleLedgerRows = [
  { code: "IS1101", title: "Fundamentals of Information Systems", credits: "3.0", grade: "A", points: "4.00" },
  { code: "IS1102", title: "Structured Programming Techniques", credits: "3.0", grade: "A-", points: "3.70" },
  { code: "IS2101", title: "Database Management Systems", credits: "3.0", grade: "A+", points: "4.00" },
  { code: "IS2203", title: "Enterprise Systems Architecture", credits: "3.0", grade: "A-", points: "3.70" },
  { code: "IS3102", title: "Information Security & Governance", credits: "3.0", grade: "C (Cap)", points: "2.00" },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-base text-ink-primary">
      <PublicHeader />

      <main className="mx-auto max-w-[1320px] px-4 sm:px-6 lg:px-8">
        {/* Asymmetric Split Hero */}
        <section className="grid items-center gap-10 py-12 lg:min-h-[calc(100vh-88px)] lg:grid-cols-12 lg:gap-12 lg:py-16">
          <div className="space-y-6 lg:col-span-5">
            <div className="inline-flex items-center gap-2 rounded-[8px] border border-hairline bg-card px-3 py-1.5 text-xs text-ink-secondary">
              <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
              <span>FOC Student Handbook 2022/2023 compliant</span>
            </div>

            <h1 className="font-display text-4xl font-normal tracking-tight text-ink-primary sm:text-5xl lg:text-[52px] lg:leading-[1.08]">
              Verified academic records and GPA ledger for Sabaragamuwa Computing
            </h1>

            <p className="max-w-lg text-base leading-relaxed text-ink-secondary">
              GradeLens maintains the official examination result registry for BScHons in
              Information Systems and Computing & Information Systems cohorts, pairing
              human-verified PDF transcription with exact Senate weighting rules.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link
                href="/login"
                className="inline-flex h-10 items-center gap-2 rounded-[8px] bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover transition-colors"
              >
                <span>Sign in to portal</span>
                <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
              </Link>
              <Link
                href="/leaderboard"
                className="inline-flex h-10 items-center rounded-[8px] border border-hairline-strong bg-card px-5 text-sm font-medium text-ink-primary hover:bg-raised transition-colors"
              >
                View cohort leaderboard
              </Link>
            </div>

            <div className="grid grid-cols-3 gap-4 border-t border-hairline pt-6">
              <div>
                <div className="font-mono text-lg font-medium text-ink-primary tabular-nums">
                  139 cr
                </div>
                <div className="mt-0.5 text-xs text-ink-muted">Honours curriculum</div>
              </div>
              <div>
                <div className="font-mono text-lg font-medium text-ink-primary tabular-nums">
                  0.2·0.2·0.3·0.3
                </div>
                <div className="mt-0.5 text-xs text-ink-muted">Weighted FGPA rule</div>
              </div>
              <div>
                <div className="font-mono text-lg font-medium text-ink-primary tabular-nums">
                  C (2.00)
                </div>
                <div className="mt-0.5 text-xs text-ink-muted">Repeat attempt cap</div>
              </div>
            </div>
          </div>

          {/* Live Coded Transcript Ledger Preview Moment */}
          <div className="lg:col-span-7">
            <div className="rounded-[16px] border border-hairline-strong bg-card p-5 sm:p-7">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
                <div>
                  <div className="text-xs text-ink-muted">
                    Faculty of Computing · Official Transcript Extract
                  </div>
                  <h2 className="mt-1 font-display text-2xl font-medium text-ink-primary">
                    BScHons in Information Systems
                  </h2>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 font-mono text-xs text-ink-secondary tabular-nums">
                    <span>Index: IS/2022/041</span>
                    <span className="text-hairline-strong">|</span>
                    <span>Batch 2022</span>
                    <span className="text-hairline-strong">|</span>
                    <span>Credits: 94.0 GPA</span>
                  </div>
                </div>

                <div className="rounded-[10px] border border-accent/25 bg-accent-subtle px-4 py-2.5 text-right">
                  <div className="text-xs text-ink-secondary">Weighted FGPA</div>
                  <div className="font-mono text-2xl font-semibold text-accent tabular-nums">
                    3.74
                  </div>
                  <div className="text-xs font-medium text-ink-primary">
                    First Class standing
                  </div>
                </div>
              </div>

              <div className="mt-5 grid grid-cols-4 gap-3">
                {[
                  { yr: "Year 1", wt: "20%", val: "3.62" },
                  { yr: "Year 2", wt: "20%", val: "3.76" },
                  { yr: "Year 3", wt: "30%", val: "3.77" },
                  { yr: "Year 4", wt: "30%", val: "In progress" },
                ].map((item) => (
                  <div
                    key={item.yr}
                    className="rounded-[8px] border border-hairline bg-base px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between text-xs text-ink-muted">
                      <span>{item.yr}</span>
                      <span className="font-mono tabular-nums">{item.wt}</span>
                    </div>
                    <div className="mt-1 font-mono text-sm font-medium text-ink-primary tabular-nums">
                      {item.val}
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-5 overflow-x-auto rounded-[10px] border border-hairline">
                <table className="w-full border-collapse text-left text-xs sm:text-sm">
                  <thead>
                    <tr className="border-b border-hairline bg-raised text-ink-secondary">
                      <th className="px-3.5 py-2.5 font-medium">Module</th>
                      <th className="hidden px-3.5 py-2.5 font-medium sm:table-cell">
                        Title
                      </th>
                      <th className="px-3.5 py-2.5 text-right font-medium">Cr</th>
                      <th className="px-3.5 py-2.5 text-right font-medium">Grade</th>
                      <th className="px-3.5 py-2.5 text-right font-medium">GP</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {sampleLedgerRows.map((row) => (
                      <tr key={row.code}>
                        <td className="px-3.5 py-2.5 font-mono text-xs font-medium text-ink-primary tabular-nums">
                          {row.code}
                        </td>
                        <td className="hidden px-3.5 py-2.5 text-ink-secondary sm:table-cell">
                          {row.title}
                        </td>
                        <td className="px-3.5 py-2.5 text-right font-mono text-ink-secondary tabular-nums">
                          {row.credits}
                        </td>
                        <td className="px-3.5 py-2.5 text-right">
                          <Badge
                            tone={row.grade.includes("Cap") ? "warning" : "success"}
                            mono
                          >
                            {row.grade}
                          </Badge>
                        </td>
                        <td className="px-3.5 py-2.5 text-right font-mono text-ink-primary tabular-nums">
                          {row.points}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                <span>Non-GPA modules (IS1110, IS1111, IS2112) excluded from GPA denominator</span>
                <span className="font-mono tabular-nums">Ledger verification ref: FOC-2026</span>
              </div>
            </div>
          </div>
        </section>

        {/* Quiet Specification Strip */}
        <section className="grid gap-6 border-t border-hairline py-12 md:grid-cols-3">
          <div className="rounded-[12px] border border-hairline bg-card p-6">
            <FileCheck2 className="h-5 w-5 text-accent" strokeWidth={1.5} />
            <h3 className="mt-4 font-display text-xl font-medium text-ink-primary">
              Verified OCR staging
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-ink-secondary">
              Scanned PDF result sheets enter an audited staging workbench where
              registrars resolve ambiguous glyphs, repeat caps, and unenrolled indices
              before publication.
            </p>
          </div>

          <div className="rounded-[12px] border border-hairline bg-card p-6">
            <BookOpenCheck className="h-5 w-5 text-accent" strokeWidth={1.5} />
            <h3 className="mt-4 font-display text-xl font-medium text-ink-primary">
              Handbook-exact computation
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-ink-secondary">
              Enforces the 2022/2023 Faculty Handbook rules automatically: 0.2·Y1 +
              0.2·Y2 + 0.3·Y3 + 0.3·Y4 weighting, repeat C-caps, and non-GPA exclusions.
            </p>
          </div>

          <div className="rounded-[12px] border border-hairline bg-card p-6">
            <LockKeyhole className="h-5 w-5 text-accent" strokeWidth={1.5} />
            <h3 className="mt-4 font-display text-xl font-medium text-ink-primary">
              Zero PII cohort ranking
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-ink-secondary">
              Public cohort leaderboards omit student names and emails entirely,
              displaying only index numbers or opt-in anonymous aliases alongside
              verified GPAs.
            </p>
          </div>
        </section>
      </main>

      <footer className="border-t border-hairline py-8">
        <div className="mx-auto flex max-w-[1320px] flex-col items-start justify-between gap-4 px-4 text-xs text-ink-muted sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <span>
            GradeLens · Academic Result Registry, Faculty of Computing, Sabaragamuwa
            University of Sri Lanka
          </span>
          <div className="flex items-center gap-4">
            <Link href="/leaderboard" className="hover:text-ink-primary transition-colors">
              Cohort Leaderboard
            </Link>
            <Link href="/claim" className="hover:text-ink-primary transition-colors">
              Claim Index
            </Link>
            <Link href="/login" className="hover:text-ink-primary transition-colors">
              Portal Sign In
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
