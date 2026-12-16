import { Link } from 'react-router-dom';
import { Sparkles, Receipt, TrendingUp, Shield, MessageCircle, User, Mail, Linkedin } from 'lucide-react';

const PILLARS = [
  {
    icon: Receipt,
    title: 'Capture every receipt',
    text: 'Photo, PDF, or email forward — AI extracts vendor, amount, date, and category automatically.',
  },
  {
    icon: Shield,
    title: 'Catch what you miss',
    text: 'Bank sync flags undocumented charges. Duplicate detection keeps books clean before tax season.',
  },
  {
    icon: TrendingUp,
    title: 'Plan from real numbers',
    text: 'Budgets, savings goals, cash runway, and Ask Zeno — answers from your actual books.',
  },
  {
    icon: Sparkles,
    title: 'Export tax-ready',
    text: 'Excel, CSV, or PDF with Schedule C-friendly categories for your accountant.',
  },
];

export default function About() {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-2">
          About Zeno
        </h1>
        <p className="text-gray-600 dark:text-gray-400 text-lg max-w-2xl">
          The AI copilot for small and medium businesses who run their own books.
        </p>
      </div>

      <div className="bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-2xl p-8 text-white">
        <h2 className="text-2xl font-bold mb-3">Why Zeno exists</h2>
        <p className="text-blue-50 leading-relaxed max-w-2xl">
          Most solo operators do not need a full accounting suite on day one. They need receipts captured at point of spend,
          categories that hold up at tax time, and a clear view of burn rate and runway. Zeno is built for that —
          receipt-first, copilot-second — so your books stay complete without eating your weekends.
        </p>
      </div>

      <div className="bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-2xl p-8 text-white">
        <div className="flex flex-col md:flex-row items-start gap-6">
          <div className="p-4 bg-white/20 rounded-2xl backdrop-blur-sm">
            <User size={40} />
          </div>
          <div className="flex-1">
            <h2 className="text-2xl font-bold mb-1">Meet the founder</h2>
            <p className="text-xl font-semibold text-blue-50 mb-3">Niraj Patil</p>
            <p className="text-blue-50 leading-relaxed max-w-2xl mb-6">
              I built Zeno because tracking receipts shouldn&apos;t take a weekend every quarter. As a solo builder,
              I ship fast and listen closely — early user feedback directly shapes what we build next.
            </p>
            <div className="flex flex-wrap gap-3">
              <a
                href="mailto:support@zeno.example.com"
                className="px-5 py-2.5 bg-white/20 backdrop-blur-sm text-white font-semibold rounded-xl hover:bg-white/30 transition-all flex items-center gap-2 text-sm"
              >
                <Mail size={16} />
                Email me
              </a>
              <a
                href="https://www.linkedin.com/in/nirajpatil01/"
                target="_blank"
                rel="noopener noreferrer"
                className="px-5 py-2.5 border border-white/40 text-white font-semibold rounded-xl hover:bg-white/10 transition-all flex items-center gap-2 text-sm"
              >
                <Linkedin size={16} />
                LinkedIn
              </a>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {PILLARS.map(({ icon: Icon, title, text }) => (
          <div
            key={title}
            className="bg-white dark:bg-gray-800 rounded-2xl p-6 border border-gray-200 dark:border-gray-700"
          >
            <div className="p-3 bg-[#17B5BD]/10 dark:bg-[#17B5BD]/20 rounded-xl w-fit mb-4">
              <Icon className="text-[#17B5BD]" size={24} />
            </div>
            <h3 className="font-semibold text-gray-900 dark:text-white mb-2 text-lg">{title}</h3>
            <p className="text-gray-600 dark:text-gray-400 text-sm leading-relaxed">{text}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 border border-gray-200 dark:border-gray-700">
          <h3 className="font-semibold text-gray-900 dark:text-white mb-2 text-lg">Pricing</h3>
          <p className="text-gray-600 dark:text-gray-400 text-sm leading-relaxed">
            <strong className="text-gray-900 dark:text-white">Free</strong> — unlimited receipt scanning, budgets, savings goals, cash runway.
            <br /><br />
            <strong className="text-gray-900 dark:text-white">Zeno Tax — $29/mo</strong> — deduction finder, quarterly estimates, bank sync, email forwarding, Ask Zeno, accountant package.
          </p>
          <Link to="/pricing" className="inline-block mt-4 text-[#0E8C80] font-semibold text-sm hover:underline">
            See full pricing →
          </Link>
        </div>
        <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 border border-gray-200 dark:border-gray-700">
          <h3 className="font-semibold text-gray-900 dark:text-white mb-2 text-lg">Also from Zeno</h3>
          <p className="text-gray-600 dark:text-gray-400 text-sm leading-relaxed">
            <Link to="/area44" className="text-[#0E8C80] font-semibold hover:underline">Area 44</Link> — unified fraud
            and AML detection for risk teams. Same brand, separate B2B product.
          </p>
        </div>
      </div>

      <div className="bg-blue-50 dark:bg-blue-900/20 rounded-2xl p-6 border border-blue-200 dark:border-blue-800">
        <div className="flex items-start gap-4">
          <div className="p-3 bg-blue-100 dark:bg-blue-900/30 rounded-xl">
            <MessageCircle className="text-blue-600 dark:text-blue-400" size={24} />
          </div>
          <div className="flex-1">
            <h3 className="font-semibold text-blue-900 dark:text-blue-200 mb-2 text-lg">
              Questions or feedback?
            </h3>
            <p className="text-blue-800 dark:text-blue-300 mb-4 text-sm leading-relaxed">
              We read every message. Bug reports, feature ideas, and billing questions — reach the team directly.
            </p>
            <a
              href="mailto:support@zeno.example.com"
              className="inline-block px-6 py-3 bg-blue-600 dark:bg-blue-700 text-white font-semibold rounded-xl hover:bg-blue-700 dark:hover:bg-blue-600 transition-all"
            >
              support@zeno.example.com
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
