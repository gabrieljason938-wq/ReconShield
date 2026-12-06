import { BookOpen, Shield, Key, ExternalLink, HelpCircle } from 'lucide-react';

export default function HelpPage() {
  const topics = [
    {
      title: 'Scoping & Target Validation',
      desc: 'Verify hostname ownership via DNS TXT records before executing high-volume penetration probes.',
      tag: 'Prerequisites',
    },
    {
      title: 'Interpreting CVSS v3.1 Scores',
      desc: 'Understand the mathematical baseline of telemetry metrics: Attack Vector, Complexity, and Privileges Required.',
      tag: 'Scoring Guide',
    },
    {
      title: 'API Authentication & Token Rotation',
      desc: 'Authenticate automated CI/CD runners using bearer service tokens with least privilege scopes.',
      tag: 'Integration',
    },
    {
      title: 'Remediating Critical TLS Weaknesses',
      desc: 'Step-by-step instructions to renew expired certificates and harden cipher suites to TLS 1.3.',
      tag: 'Remediation',
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-bold tracking-tight text-[#17211B]">Help & Documentation</h1>
        <p className="text-sm text-[#69756D]">
          Operational guides, vulnerability remediation playbooks, and system architecture.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {topics.map((t) => (
          <div
            key={t.title}
            className="p-5 rounded-card bg-white border border-[#E5E7EB] shadow-level-1 flex flex-col justify-between hover:border-[#26734D] transition-colors"
          >
            <div className="flex flex-col gap-2">
              <span className="text-[10px] font-mono font-bold text-[#26734D] uppercase tracking-wider">
                {t.tag}
              </span>
              <h2 className="text-sm font-bold text-[#17211B]">{t.title}</h2>
              <p className="text-xs text-[#69756D] leading-relaxed">{t.desc}</p>
            </div>
            <div className="mt-4 pt-3 border-t border-[#E5E7EB] flex items-center justify-between">
              <span className="text-xs font-semibold text-[#26734D]">Read documentation</span>
              <ExternalLink size={14} className="text-[#69756D]" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
