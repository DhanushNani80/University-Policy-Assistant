import React, { useState } from 'react';
import {
  AlertTriangle,
  Check,
  Clipboard,
  Copy,
  GraduationCap,
  RotateCw,
  UserRound
} from 'lucide-react';
import SourceCitation from './SourceCitation';

function renderInline(text, keyPrefix) {
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\[(?:C\d+(?:,\s*C\d+)*)\])/g;
  const parts = text.split(pattern);

  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={`${keyPrefix}-${index}`}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={`${keyPrefix}-${index}`}>{part.slice(1, -1)}</code>;
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return <em key={`${keyPrefix}-${index}`}>{part.slice(1, -1)}</em>;
    }
    if (/^\[(?:C\d+(?:,\s*C\d+)*)\]$/.test(part)) {
      return <span className="inline-citation" key={`${keyPrefix}-${index}`}>{part}</span>;
    }
    return part;
  });
}

function formatAnswer(text) {
  const lines = String(text || '').replace(/\r\n/g, '\n').split('\n');
  const blocks = [];
  let paragraph = [];
  let list = [];
  let listType = '';

  const flushParagraph = () => {
    if (paragraph.length) {
      blocks.push({ type: 'paragraph', text: paragraph.join(' ') });
      paragraph = [];
    }
  };
  const flushList = () => {
    if (list.length) {
      blocks.push({ type: listType, items: list });
      list = [];
      listType = '';
    }
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    const bullet = trimmed.match(/^[-*•]\s+(.+)$/);
    const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);
    const heading = trimmed.match(/^#{1,3}\s+(.+)$/);

    if (!trimmed) {
      flushParagraph();
      flushList();
    } else if (bullet || numbered) {
      flushParagraph();
      const currentType = bullet ? 'ul' : 'ol';
      if (listType && listType !== currentType) flushList();
      listType = currentType;
      list.push((bullet || numbered)[1]);
    } else if (heading) {
      flushParagraph();
      flushList();
      blocks.push({ type: 'heading', text: heading[1] });
    } else {
      flushList();
      paragraph.push(trimmed);
    }
  });

  flushParagraph();
  flushList();

  return blocks.map((block, index) => {
    const content = renderInline(block.text || '', `answer-${index}`);
    if (block.type === 'heading') return <h3 key={index}>{content}</h3>;
    if (block.type === 'ul' || block.type === 'ol') {
      const ListTag = block.type;
      return (
        <ListTag key={index}>
          {block.items.map((item, itemIndex) => (
            <li key={itemIndex}>{renderInline(item, `list-${index}-${itemIndex}`)}</li>
          ))}
        </ListTag>
      );
    }
    return <p key={index}>{content}</p>;
  });
}

export default function MessageBubble({ message, onOpenPagePreview, onRegenerate }) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const isUser = message.sender === 'user';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.text || '');
      setCopied(true);
      setCopyError(false);
      setTimeout(() => setCopied(false), 1800);
    } catch (error) {
      setCopyError(true);
      setTimeout(() => setCopyError(false), 2400);
    }
  };

  if (isUser) {
    return (
      <article className="message-row message-row--user animate-fade-in">
        <div className="user-message-content">
          <div className="user-message-meta"><span>You</span><span className="user-avatar"><UserRound size={14} /></span></div>
          <div className="msg-bubble-user">{message.text}</div>
        </div>
      </article>
    );
  }

  return (
    <article className="message-row message-row--assistant animate-fade-in">
      <div className="assistant-avatar"><GraduationCap size={18} /></div>
      <div className="assistant-message-content">
        <div className="assistant-message-heading">
          <div className="assistant-identity">
            <strong>Policy Assistant</strong>
            <span className="verified-answer"><span /> Source-grounded</span>
            {message.modelUsed && <span className="msg-model-tag">{message.modelUsed}</span>}
          </div>
          <div className="message-actions">
            <button className="icon-button message-action" onClick={handleCopy} title="Copy answer" aria-label="Copy answer">
              {copied ? <Check size={15} /> : <Copy size={15} />}
            </button>
            {onRegenerate && (
              <button
                className="icon-button message-action"
                onClick={() => onRegenerate(message)}
                title="Regenerate answer"
                aria-label="Regenerate answer"
              >
                <RotateCw size={15} />
              </button>
            )}
          </div>
        </div>

        {copied && <span className="copy-feedback" role="status">Answer copied</span>}
        {copyError && <span className="copy-feedback copy-feedback--error" role="status">Clipboard access is unavailable</span>}

        {message.hasSufficientEvidence === false && (
          <div className="evidence-notice">
            <AlertTriangle size={15} />
            <span>The indexed documents do not provide enough authoritative evidence to establish a definitive answer.</span>
          </div>
        )}

        <div className="msg-body">{formatAnswer(message.text)}</div>

        {message.sources?.length > 0 && (
          <section className="citations-section">
            <div className="citations-heading">
              <div>
                <span className="citations-icon"><Clipboard size={14} /></span>
                <strong>Sources</strong>
              </div>
              <span>{message.sources.length} {message.sources.length === 1 ? 'reference' : 'references'}</span>
            </div>
            <div className="citations-list">
              {message.sources.map((citation, index) => (
                <SourceCitation
                  key={citation.citation_id || citation.chunk_id || index}
                  citation={citation}
                  onOpenPagePreview={onOpenPagePreview}
                />
              ))}
            </div>
          </section>
        )}
      </div>
    </article>
  );
}
