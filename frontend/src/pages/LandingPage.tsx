import React from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileSpreadsheet,
  QrCode,
  Scale,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { BrandLogo, Card, PrimaryButton, SecondaryButton } from "../components/ui/DesignSystem";
import { useAuth } from "../lib/auth";

export function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-[#F7F6F1] text-[#343B38]">
      {/* A. Navigation */}
      <header className="sticky top-0 z-30 border-b border-[#DDE2DC] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
          <Link to="/" className="focus:outline-none">
            <BrandLogo />
          </Link>

          <nav className="hidden items-center gap-7 text-sm font-medium text-[#68736D] md:flex">
            <a href="#home" className="hover:text-[#343B38]">Home</a>
            <a href="#features" className="hover:text-[#343B38]">Features</a>
            <a href="#how-it-works" className="hover:text-[#343B38]">About</a>
            <a href="#contact" className="hover:text-[#343B38]">Contact</a>
          </nav>

          <div className="flex items-center gap-3">
            {user ? (
              <Link to="/app">
                <PrimaryButton>Open Dashboard</PrimaryButton>
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-3 py-2 text-sm font-medium text-[#343B38] hover:text-[#315B48]"
                >
                  Login
                </Link>
                <Link to="/register">
                  <PrimaryButton>Get Started</PrimaryButton>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* B. Hero Section */}
      <section id="home" className="border-b border-[#DDE2DC] bg-[#F7F6F1]">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:py-20 lg:px-8">
          <div className="lg:col-span-6">
            <div className="mb-4 inline-flex items-center gap-2 rounded-md border border-[#DDE2DC] bg-white px-3 py-1 text-xs font-medium text-[#315B48]">
              <span className="h-2 w-2 rounded-full bg-[#315B48]" />
              Built for Indian MSME Job-Work Manufacturing
            </div>
            <h1 className="font-display text-3xl font-bold leading-tight text-[#343B38] sm:text-5xl sm:leading-[1.12]">
              Track Every Material. Control Every Process.
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-[#68736D] sm:text-lg">
              An intelligent material tracking and reconciliation platform designed to simplify job-work operations for Indian MSMEs.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Link to={user ? "/app" : "/register"}>
                <PrimaryButton className="px-5 py-2.5 text-sm">
                  Get Started <ArrowRight className="h-4 w-4" />
                </PrimaryButton>
              </Link>
              <a href="#features">
                <SecondaryButton className="px-5 py-2.5 text-sm">Explore Platform</SecondaryButton>
              </a>
            </div>
            <div className="mt-8 grid grid-cols-3 gap-4 border-t border-[#DDE2DC] pt-6">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[#68736D]">Worker Access</p>
                <p className="mt-1 text-sm font-semibold text-[#343B38]">Zero-App QR Scan</p>
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[#68736D]">Reconciliation</p>
                <p className="mt-1 text-sm font-semibold text-[#343B38]">Kg-to-Piece Ledger</p>
              </div>
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-[#68736D]">Audit Trail</p>
                <p className="mt-1 text-sm font-semibold text-[#343B38]">SHA-256 Chained</p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-lg border border-[#DDE2DC] bg-white p-2 shadow-card">
              <img
                src="/images/hero-cnc.jpg"
                alt="CNC machining center milling precision steel components in natural daylight"
                className="aspect-[16/10] w-full rounded object-cover"
              />
            </div>
          </div>
        </div>
      </section>

      {/* C. Problem Section */}
      <section className="border-b border-[#DDE2DC] bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">The Operational Gap</p>
            <h2 className="mt-2 font-display text-2xl font-bold text-[#343B38] sm:text-3xl">
              Why paper challans and WhatsApp threads break material control
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#68736D] sm:text-base">
              Sending raw steel, sheet metal, or castings to external CNC, plating, and heat-treatment workshops creates blind spots the moment material leaves your gate.
            </p>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                icon: FileSpreadsheet,
                title: "Lost Paper Challans",
                desc: "Carbon-copy challan books smudge, go missing on shop floors, and require manual re-entry into Excel.",
              },
              {
                icon: AlertTriangle,
                title: "Unverified Partial Returns",
                desc: "Partial lots return across weeks with mixed scrap, rework, and good pieces that rarely tie back to dispatch weight.",
              },
              {
                icon: Scale,
                title: "Unit & Loss Disputes",
                desc: "Converting kg of bar stock into finished bolts or brackets without agreed process-loss tolerances causes billing friction.",
              },
              {
                icon: ClipboardCheck,
                title: "Delayed Month-End Closure",
                desc: "Reconciling pending stock across 10+ job workers takes days of phone calls before accounts can close.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.title} className="bg-[#F7F6F1] p-5">
                  <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-md border border-[#DDE2DC] bg-white text-[#315B48]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="text-base font-semibold text-[#343B38]">{item.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#68736D]">{item.desc}</p>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* D. Solution Section */}
      <section className="border-b border-[#DDE2DC] bg-[#F7F6F1] py-16">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-lg border border-[#DDE2DC] bg-white p-2 shadow-card">
              <img
                src="/images/factory-floor.jpg"
                alt="Organized steel bar storage racks and machining stations on a clean factory floor"
                className="aspect-[4/3] w-full rounded object-cover"
              />
            </div>
          </div>
          <div className="lg:col-span-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">The KaryaTrace Solution</p>
            <h2 className="mt-2 font-display text-2xl font-bold text-[#343B38] sm:text-3xl">
              One verifiable ledger connecting your workshop and every job worker
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#68736D] sm:text-base">
              The principal workshop creates digital delivery challans with unique QR codes. External job workers scan the challan on any mobile browser—without installing an app or creating an account—to confirm receipt, log partial returns, and attach weighbridge photos.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-[#343B38]">
              {[
                "Principal workshop retains full administrative control and tolerance rules.",
                "Job workers confirm quantities in seconds via revocable QR tokens.",
                "Every gram of good output, rework, scrap, and process loss balances deterministically.",
              ].map((line) => (
                <li key={line} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#315B48]" />
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* E. Core Features Section */}
      <section id="features" className="border-b border-[#DDE2DC] bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">Core Capabilities</p>
              <h2 className="mt-2 font-display text-2xl font-bold text-[#343B38] sm:text-3xl">
                Built for real shop-floor material accounting
              </h2>
              <div className="mt-8 grid gap-4 sm:grid-cols-2">
                {[
                  {
                    icon: QrCode,
                    title: "QR-Based Challan Tracking",
                    desc: "Generate printable delivery challans with unique, revocable QR access links for instant mobile confirmation.",
                  },
                  {
                    icon: Scale,
                    title: "Deterministic Reconciliation",
                    desc: "Track Dispatched = Good + Rework + Scrap + Process Loss + Pending + Variance with kg-to-piece conversion.",
                  },
                  {
                    icon: Users,
                    title: "Job Worker Directory",
                    desc: "Maintain vendor capabilities, contact details, active challans, and historical turnaround performance.",
                  },
                  {
                    icon: ShieldCheck,
                    title: "Evidence & Hash-Chained Audit",
                    desc: "Store weighbridge slips and return photos with SHA-256 checksums and tamper-evident event chaining.",
                  },
                  {
                    icon: AlertTriangle,
                    title: "Automated Dispute Flagging",
                    desc: "Flag receipt mismatches, excess process loss, and overdue returns using configurable workshop tolerances.",
                  },
                  {
                    icon: FileSpreadsheet,
                    title: "PDF & CSV Operational Reports",
                    desc: "Export dispatch, pending, scrap, worker performance, and challan history reports in one click.",
                  },
                ].map((f) => {
                  const Icon = f.icon;
                  return (
                    <Card key={f.title} className="p-4">
                      <div className="flex items-center gap-2.5">
                        <div className="flex h-8 w-8 items-center justify-center rounded bg-[#EBF1ED] text-[#315B48]">
                          <Icon className="h-4 w-4" />
                        </div>
                        <h3 className="text-sm font-semibold text-[#343B38]">{f.title}</h3>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-[#68736D]">{f.desc}</p>
                    </Card>
                  );
                })}
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="overflow-hidden rounded-lg border border-[#DDE2DC] bg-[#F7F6F1] p-2">
                <img
                  src="/images/steel-components.jpg"
                  alt="Precision machined steel bolts, fittings, raw bar stock, and caliper on inspection bench"
                  className="aspect-[4/3] w-full rounded object-cover"
                />
                <div className="p-3">
                  <p className="text-xs font-semibold text-[#343B38]">Kg-to-Piece Conversion Example</p>
                  <p className="mt-1 text-xs text-[#68736D]">
                    100 kg EN8 bar dispatched → 160 hex bolts (36.8 kg) + 3.2 kg scrap + 2 kg rework + 58 kg pending.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* F. AI Intelligence Preview (Future Roadmap) */}
      <section className="border-b border-[#DDE2DC] bg-[#EAE8E0]/55 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded border border-[#DDE2DC] bg-white px-2.5 py-1 text-xs font-medium text-[#315B48]">
                <Sparkles className="h-3.5 w-3.5" />
                Upcoming Roadmap — Phase 2 Preview
              </div>
              <h2 className="mt-2 font-display text-2xl font-bold text-[#343B38]">
                Future Intelligence Capabilities
              </h2>
              <p className="mt-1.5 max-w-2xl text-sm text-[#68736D]">
                Phase 1 establishes deterministic accounting and verifiable evidence. Future releases will layer assistive intelligence on top of your clean ledger:
              </p>
            </div>
          </div>

          <div className="mt-7 grid gap-4 md:grid-cols-3">
            {[
              {
                title: "Weighbridge & Challan OCR (Planned)",
                desc: "Extract weights, batch numbers, and vehicle details automatically from uploaded paper slip photos.",
              },
              {
                title: "Delay & Yield Anomaly Signals (Planned)",
                desc: "Predict late returns and highlight unusual scrap trends across job workers before month-end.",
              },
              {
                title: "GST ITC-04 Register Export (Planned)",
                desc: "Format reconciled job-work movement into structured ITC-04 review sheets for your CA team.",
              },
            ].map((item) => (
              <Card key={item.title} className="p-5">
                <h3 className="text-sm font-semibold text-[#343B38]">{item.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-[#68736D]">{item.desc}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* G. How It Works */}
      <section id="how-it-works" className="border-b border-[#DDE2DC] bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">Dispatch-to-Return Workflow</p>
            <h2 className="mt-2 font-display text-2xl font-bold text-[#343B38] sm:text-3xl">
              Four structured steps from gate pass to reconciliation
            </h2>
          </div>

          <div className="mt-10 grid gap-5 md:grid-cols-4">
            {[
              {
                step: "01",
                title: "Create Digital Challan",
                desc: "Select job worker, raw material, batch, conversion rule, and expected return date to generate a QR challan.",
              },
              {
                step: "02",
                title: "Worker Scans QR",
                desc: "Job worker opens the mobile web link with zero login to confirm received weight or report a gate mismatch.",
              },
              {
                step: "03",
                title: "Log Partial Returns",
                desc: "Record finished pieces, rework, scrap, and process loss across multiple partial deliveries with photo proof.",
              },
              {
                step: "04",
                title: "Reconcile & Audit",
                desc: "Review automated tolerance alerts, transfer rework to good stock, and export PDF/CSV audit reports.",
              },
            ].map((s) => (
              <Card key={s.step} className="bg-[#F7F6F1] p-5">
                <span className="inline-block rounded bg-[#315B48] px-2 py-0.5 text-xs font-semibold text-white">
                  Step {s.step}
                </span>
                <h3 className="mt-3 text-base font-semibold text-[#343B38]">{s.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#68736D]">{s.desc}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* H. Footer */}
      <footer id="contact" className="bg-[#EAE8E0] py-12 text-sm text-[#68736D]">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 sm:px-6 md:grid-cols-3 lg:px-8">
          <div>
            <BrandLogo />
            <p className="mt-3 text-xs leading-relaxed text-[#68736D]">
              Track Every Material. Control Every Process. Purpose-built material traceability and job-work reconciliation for Indian MSMEs.
            </p>
          </div>
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#343B38]">Platform</h4>
            <ul className="mt-3 space-y-2 text-xs">
              <li><a href="#features" className="hover:text-[#343B38]">Core Features</a></li>
              <li><a href="#how-it-works" className="hover:text-[#343B38]">How It Works</a></li>
              <li><Link to="/login" className="hover:text-[#343B38]">Workshop Login</Link></li>
              <li><Link to="/register" className="hover:text-[#343B38]">Create Workshop Account</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#343B38]">Contact</h4>
            <p className="mt-3 text-xs">KaryaTrace Industrial Software</p>
            <p className="mt-1 text-xs">Pune, Maharashtra, India</p>
            <p className="mt-1 text-xs">support@karyatrace.in</p>
          </div>
        </div>
        <div className="mx-auto mt-10 max-w-7xl border-t border-[#DDE2DC] px-4 pt-6 text-xs text-[#68736D] sm:px-6 lg:px-8">
          © {new Date().getFullYear()} KaryaTrace. Phase 1 Core Platform.
        </div>
      </footer>
    </div>
  );
}
