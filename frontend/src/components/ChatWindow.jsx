import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowUp,
  BookOpen,
  FileCheck2,
  GraduationCap,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Trash2
} from 'lucide-react';
import MessageBubble from './MessageBubble';
import LoadingIndicator from './LoadingIndicator';

const SUGGESTED_QUESTIONS = [
  {
    title: 'Attendance & Examinations',
    detail: 'Attendance eligibility, exam rules and assessment',
    icon: FileCheck2,
    question: 'What attendance requirements apply for appearing in semester examinations?'
  },
  {
    title: 'Anti-Ragging Regulations',
    detail: 'University rules and reporting guidance',
    icon: ShieldCheck,
    question: 'What do the indexed university policies say about anti-ragging regulations?'
  },
  {
    title: 'Scholarships & Financial Aid',
    detail: 'Available support and policy conditions',
    icon: Sparkles,
    question: 'What scholarship and financial aid policies are available to students?'
  },
  {
    title: 'Hostel Rules',
    detail: 'Residential conduct and accommodation',
    icon: BookOpen,
    question: 'What university policy documents describe hostel rules and student conduct?'
  },
  {
    title: 'Student Code of Conduct',
    detail: 'Expectations, conduct and responsibilities',
    icon: GraduationCap,
    question: 'What are the student conduct expectations described in university policies?'
  },
  {
    title: 'Fee Concession Policies',
    detail: 'Tuition concessions and eligibility information',
    icon: FileCheck2,
    question: 'What fee concessions or tuition assistance are described in the indexed policies?'
  }
];

export default function ChatWindow({
  messages,
  loading,
  requestPending,
  error,
  onSendMessage,
  onClearChat,
  onRetryLast,
  onRegenerate,
  onOpenPagePreview
}) {
  const [inputText, setInputText] = useState('');
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, loading]);

  const handleSubmit = (event) => {
    event?.preventDefault();
    const clean = inputText.trim();
    if (!clean || requestPending) return;
    onSendMessage(clean);
    setInputText('');
  };

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="chat-panel">
      <div className="chat-toolbar">
        <div className="chat-toolbar-context">
          <div className="chat-toolbar-mark"><Sparkles size={15} /></div>
          <div>
            <span className="chat-toolbar-title">University policy Q&amp;A</span>
            <span className="chat-toolbar-subtitle">Answers grounded in official documents</span>
          </div>
        </div>
        {messages.length > 0 && (
          <button
            className="btn btn-ghost btn-sm"
            onClick={onClearChat}
            disabled={requestPending}
            title="Clear conversation"
          >
            <Trash2 size={14} />
            <span>New chat</span>
          </button>
        )}
      </div>

      <div className="messages-area" aria-live="polite">
        {messages.length === 0 && (
          <section className="welcome-screen animate-fade-in">
            <div className="welcome-eyebrow"><span className="welcome-eyebrow-dot" /> UNIVERSITY KNOWLEDGE, MADE CLEAR</div>
            <div className="welcome-emblem"><GraduationCap size={27} strokeWidth={1.7} /></div>
            <h1>Your University Policy Assistant</h1>
            <p className="welcome-description">
              Get accurate answers from official university policies, regulations and guidelines.
            </p>
            <div className="suggestion-heading">
              <span>Explore a topic</span>
              <span>Questions are answered using indexed university documents</span>
            </div>
            <div className="suggestion-grid">
              {SUGGESTED_QUESTIONS.map(({ title, detail, icon: Icon, question }) => (
                <button
                  key={title}
                  className="suggestion-card"
                  onClick={() => onSendMessage(question)}
                  disabled={requestPending}
                >
                  <span className="suggestion-icon"><Icon size={17} /></span>
                  <span className="suggestion-copy">
                    <strong>{title}</strong>
                    <span>{detail}</span>
                  </span>
                  <ArrowUp className="suggestion-arrow" size={15} />
                </button>
              ))}
            </div>
            <div className="welcome-assurance">
              <ShieldCheck size={14} />
              <span>Grounded answers with traceable source citations</span>
            </div>
          </section>
        )}

        {messages.length > 0 && (
          <div className="conversation-content">
            {messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={message}
                onRegenerate={onRegenerate}
                onOpenPagePreview={onOpenPagePreview}
              />
            ))}
          </div>
        )}

        {loading && <LoadingIndicator />}

        {error && (
          <div className="chat-error animate-fade-in" role="alert">
            <div className="chat-error-copy">
              <span className="chat-error-mark">!</span>
              <span>{error}</span>
            </div>
            <button className="btn btn-secondary btn-sm" onClick={onRetryLast} disabled={requestPending}>
              <RotateCcw size={13} /> Retry
            </button>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-area">
        <form onSubmit={handleSubmit} className="chat-input-wrap">
          <textarea
            ref={textareaRef}
            className="chat-textarea"
            value={inputText}
            onChange={(event) => setInputText(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about university policy..."
            aria-label="Ask a policy question"
            rows={1}
            maxLength={1500}
            disabled={requestPending}
          />
          <button
            type="submit"
            className="chat-send-btn"
            disabled={!inputText.trim() || requestPending}
            title={requestPending ? 'Answer is being generated' : 'Send question'}
            aria-label="Send question"
          >
            {requestPending ? <span className="send-spinner" /> : <ArrowUp size={17} />}
          </button>
        </form>
        <div className="chat-input-hint">
          <span><span className="input-hint-dot" /> Answers cite indexed policy sources</span>
          <span>{inputText.length} / 1500 <span className="hint-key">Enter to send</span></span>
        </div>
      </div>
    </div>
  );
}
