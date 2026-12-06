import * as React from 'react';
import { Copy, Check, Terminal } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface CodeBlockProps extends React.HTMLAttributes<HTMLDivElement> {
  code: string;
  language?: string;
  title?: string;
  showLineNumbers?: boolean;
  maxHeight?: string;
}

export function CodeBlock({
  code,
  language = 'text',
  title,
  showLineNumbers = false,
  maxHeight = 'max-h-96',
  className,
  ...props
}: CodeBlockProps) {
  const [copied, setCopied] = React.useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback for non-secure contexts
      const textarea = document.createElement('textarea');
      textarea.value = code;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const lines = code.trim().split('\n');

  return (
    <div
      className={cn(
        'rounded-xl border border-[#E5E7EB] bg-[#17211B] text-[#E7F4EA] overflow-hidden text-left shadow-xs',
        className,
      )}
      {...props}
    >
      {/* Header bar */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-white/10 bg-[#131E18]">
        <div className="flex items-center gap-2 min-w-0">
          <Terminal size={14} className="text-[#A6F3C4] shrink-0" aria-hidden="true" />
          {title ? (
            <span className="text-xs font-mono font-medium text-white/90 truncate">{title}</span>
          ) : (
            <span className="text-[11px] font-mono uppercase tracking-wider text-[#A6F3C4]">
              {language}
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={handleCopy}
          aria-label={copied ? 'Copied code to clipboard' : 'Copy code to clipboard'}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-mono bg-white/10 hover:bg-white/15 text-white/90 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#26734D]"
        >
          {copied ? (
            <>
              <Check size={12} className="text-[#A6F3C4]" aria-hidden="true" />
              <span className="text-[#A6F3C4]">Copied</span>
            </>
          ) : (
            <>
              <Copy size={12} aria-hidden="true" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>

      {/* Screen reader live notification */}
      <span className="sr-only" role="status" aria-live="polite">
        {copied ? 'Code copied to clipboard' : ''}
      </span>

      {/* Code content */}
      <div className={cn('p-4 overflow-x-auto overflow-y-auto font-mono text-xs leading-relaxed', maxHeight)}>
        {showLineNumbers ? (
          <table className="w-full border-collapse">
            <tbody>
              {lines.map((line, idx) => (
                <tr key={idx} className="hover:bg-white/5">
                  <td className="pr-4 text-right text-white/30 select-none w-8 align-top">
                    {idx + 1}
                  </td>
                  <td className="text-white/95 whitespace-pre font-mono">{line || ' '}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <pre className="text-white/95 whitespace-pre m-0 p-0 font-mono">{code}</pre>
        )}
      </div>
    </div>
  );
}
