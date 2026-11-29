import React, { useState } from 'react';
import { Copy, Check } from 'lucide-react';

function renderInline(text) {
  if (!text) return null;
  // Tokenize inline code (`...`), bold (**...**), italic (*...*), and links ([text](url))
  const tokenRegex = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
  const parts = String(text).split(tokenRegex);

  return parts.map((part, idx) => {
    if (!part) return null;

    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded-md font-mono text-[11px]"
          style={{
            backgroundColor: 'var(--bg-elevated)',
            color: 'var(--accent-primary)',
            border: '1px solid var(--border-subtle)',
          }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }

    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return (
        <strong key={idx} className="font-bold" style={{ color: 'var(--text-primary)' }}>
          {renderInline(part.slice(2, -2))}
        </strong>
      );
    }

    if (part.startsWith('*') && part.endsWith('*') && part.length >= 2) {
      return (
        <em key={idx} className="italic">
          {renderInline(part.slice(1, -1))}
        </em>
      );
    }

    const linkMatch = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={idx}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="underline font-semibold"
          style={{ color: 'var(--accent-primary)' }}
        >
          {linkMatch[1]}
        </a>
      );
    }

    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function CodeBlock({ lang, code }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard?.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div
      className="my-2.5 rounded-xl overflow-hidden border"
      style={{
        backgroundColor: 'var(--bg-input)',
        borderColor: 'var(--border-subtle)',
      }}
    >
      <div
        className="px-3 py-1.5 border-b flex items-center justify-between text-[10px] font-mono"
        style={{
          backgroundColor: 'var(--bg-elevated)',
          borderColor: 'var(--border-subtle)',
          color: 'var(--text-secondary)',
        }}
      >
        <span className="uppercase font-semibold">{lang || 'code'}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded hover:opacity-80 transition cursor-pointer"
          style={{ color: copied ? 'var(--accent-success)' : 'var(--text-secondary)' }}
        >
          {copied ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="p-3 overflow-x-auto text-[11px] leading-relaxed font-mono" style={{ color: 'var(--text-primary)' }}>
        <code>{code}</code>
      </pre>
    </div>
  );
}

export default function MarkdownText({ content, className = '' }) {
  if (!content) return null;

  // Split by fenced code blocks ```lang ... ```
  const segments = String(content).split(/(```[\s\S]*?```)/g);

  const renderTextBlock = (blockText, segIdx) => {
    const lines = blockText.split('\n');
    const elements = [];
    let listItems = [];
    let listType = null; // 'ul' | 'ol'

    const flushList = (keySuffix) => {
      if (listItems.length === 0) return;
      if (listType === 'ol') {
        elements.push(
          <ol key={`list-${segIdx}-${keySuffix}`} className="list-decimal pl-5 my-1.5 space-y-1">
            {listItems.map((item, i) => (
              <li key={i} className="leading-relaxed">
                {renderInline(item)}
              </li>
            ))}
          </ol>
        );
      } else {
        elements.push(
          <ul key={`list-${segIdx}-${keySuffix}`} className="list-disc pl-5 my-1.5 space-y-1">
            {listItems.map((item, i) => (
              <li key={i} className="leading-relaxed">
                {renderInline(item)}
              </li>
            ))}
          </ul>
        );
      }
      listItems = [];
      listType = null;
    };

    lines.forEach((rawLine, lineIdx) => {
      const line = rawLine.trimEnd();
      const trimmed = line.trim();

      if (!trimmed) {
        flushList(lineIdx);
        return;
      }

      // Headings (# through ####)
      const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if (headingMatch) {
        flushList(lineIdx);
        const level = headingMatch[1].length;
        const headingText = headingMatch[2];
        const sizeClass =
          level === 1
            ? 'text-base font-bold mt-3 mb-1.5 font-display'
            : level === 2
            ? 'text-sm font-bold mt-2.5 mb-1 font-display'
            : 'text-xs font-bold mt-2 mb-1 font-display';
        elements.push(
          <div key={`h-${segIdx}-${lineIdx}`} className={sizeClass} style={{ color: 'var(--text-primary)' }}>
            {renderInline(headingText)}
          </div>
        );
        return;
      }

      // Unordered list (- or *)
      const ulMatch = trimmed.match(/^[-*•]\s+(.+)$/);
      if (ulMatch) {
        if (listType && listType !== 'ul') flushList(lineIdx);
        listType = 'ul';
        listItems.push(ulMatch[1]);
        return;
      }

      // Ordered list (1. 2. etc.)
      const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
      if (olMatch) {
        if (listType && listType !== 'ol') flushList(lineIdx);
        listType = 'ol';
        listItems.push(olMatch[1]);
        return;
      }

      flushList(lineIdx);
      elements.push(
        <p key={`p-${segIdx}-${lineIdx}`} className="my-1 leading-relaxed">
          {renderInline(trimmed)}
        </p>
      );
    });

    flushList('end');
    return elements;
  };

  return (
    <div className={`space-y-1 ${className}`}>
      {segments.map((segment, segIdx) => {
        if (segment.startsWith('```') && segment.endsWith('```')) {
          const inner = segment.slice(3, -3);
          const firstNewline = inner.indexOf('\n');
          let lang = '';
          let code = inner;
          if (firstNewline !== -1) {
            lang = inner.slice(0, firstNewline).trim();
            code = inner.slice(firstNewline + 1).replace(/\n$/, '');
          } else {
            code = inner.trim();
          }
          return <CodeBlock key={`code-${segIdx}`} lang={lang} code={code} />;
        }
        return <React.Fragment key={`txt-${segIdx}`}>{renderTextBlock(segment, segIdx)}</React.Fragment>;
      })}
    </div>
  );
}
