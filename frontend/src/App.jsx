import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  FileText,
  GraduationCap,
  MessageSquareText,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Settings,
  X
} from 'lucide-react';
import ChatWindow from './components/ChatWindow';
import DocumentUpload from './components/DocumentUpload';
import DocumentList from './components/DocumentList';
import PagePreviewModal from './components/PagePreviewModal';
import {
  askQuestion,
  deleteDocument,
  fetchDocuments,
  fetchHealth,
  reprocessDocument,
  uploadDocument
} from './services/api';

const createId = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

export default function App() {
  const [conversations, setConversations] = useState([]);
  const [activeChatId, setActiveChatId] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [indexedCount, setIndexedCount] = useState(0);
  const [activeModel, setActiveModel] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [processingChatId, setProcessingChatId] = useState(null);
  const [chatError, setChatError] = useState('');
  const [docLoading, setDocLoading] = useState(false);
  const [navOpen, setNavOpen] = useState(() => window.innerWidth > 1050);
  const [documentsOpen, setDocumentsOpen] = useState(() => window.innerWidth > 760);
  const [backendOnline, setBackendOnline] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const requestInFlight = useRef(false);
  const toastTimer = useRef(null);

  const [previewModal, setPreviewModal] = useState({
    isOpen: false,
    documentId: null,
    documentName: '',
    pageNumber: 1
  });

  const activeConversation = conversations.find((item) => item.id === activeChatId);
  const messages = activeConversation?.messages || [];

  const notify = (message, type = 'success') => {
    setToast({ message, type });
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 3600);
  };

  useEffect(() => () => {
    if (toastTimer.current) clearTimeout(toastTimer.current);
  }, []);

  const loadInitialData = async () => {
    try {
      const [healthResult, documentsResult] = await Promise.allSettled([
        fetchHealth(),
        fetchDocuments()
      ]);

      if (healthResult.status === 'fulfilled') {
        setBackendOnline(true);
        setActiveModel(healthResult.value.active_model || '');
      } else {
        setBackendOnline(false);
      }

      if (documentsResult.status === 'fulfilled') {
        setDocuments(documentsResult.value.documents || []);
        setIndexedCount(documentsResult.value.indexed_count || 0);
      }
    } catch (error) {
      setBackendOnline(false);
      console.error('Error initializing application data:', error);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  useEffect(() => {
    const hasProcessing = documents.some((document) => document.processing_status === 'PROCESSING');
    if (!hasProcessing) return undefined;

    const interval = setInterval(async () => {
      try {
        const docsData = await fetchDocuments();
        setDocuments(docsData.documents || []);
        setIndexedCount(docsData.indexed_count || 0);
        setBackendOnline(true);
      } catch (error) {
        console.error('Document status refresh failed:', error);
      }
    }, 2500);

    return () => clearInterval(interval);
  }, [documents]);

  const appendMessage = (chatId, message) => {
    setConversations((current) => current.map((conversation) => (
      conversation.id === chatId
        ? { ...conversation, messages: [...conversation.messages, message] }
        : conversation
    )));
  };

  const replaceMessage = (chatId, messageId, message) => {
    setConversations((current) => current.map((conversation) => (
      conversation.id === chatId
        ? {
          ...conversation,
          messages: conversation.messages.map((item) => item.id === messageId ? message : item)
        }
        : conversation
    )));
  };

  const requestAnswer = async (question, chatId, replaceMessageId = null) => {
    if (requestInFlight.current) return;
    requestInFlight.current = true;
    setChatError('');
    setChatLoading(true);
    setProcessingChatId(chatId);

    try {
      const response = await askQuestion(question);
      setBackendOnline(true);
      if (response.model_used) setActiveModel(response.model_used);

      const assistantMessage = {
        id: replaceMessageId || createId(),
        sender: 'assistant',
        text: response.answer,
        hasSufficientEvidence: response.has_sufficient_evidence,
        sources: response.sources || [],
        modelUsed: response.model_used,
        question,
        timestamp: new Date().toISOString()
      };

      if (replaceMessageId) {
        replaceMessage(chatId, replaceMessageId, assistantMessage);
      } else {
        appendMessage(chatId, assistantMessage);
      }
    } catch (error) {
      const message = error.message || '';
      if (message.toLowerCase().includes('failed to fetch') || message.toLowerCase().includes('networkerror')) {
        setBackendOnline(false);
        setChatError('The backend could not be reached. Check the server connection and retry.');
      } else {
        setChatError(message || 'An error occurred while answering your question.');
      }
    } finally {
      requestInFlight.current = false;
      setChatLoading(false);
      setProcessingChatId(null);
    }
  };

  const handleSendMessage = (question) => {
    if (requestInFlight.current || !question.trim()) return;

    const chatId = activeChatId || createId();
    const userMessage = {
      id: createId(),
      sender: 'user',
      text: question,
      timestamp: new Date().toISOString()
    };

    if (!activeChatId) {
      setActiveChatId(chatId);
      setConversations((current) => [{
        id: chatId,
        title: question.trim(),
        updatedAt: Date.now(),
        messages: [userMessage]
      }, ...current]);
    } else {
      setConversations((current) => current.map((conversation) => (
        conversation.id === chatId
          ? {
            ...conversation,
            updatedAt: Date.now(),
            messages: [...conversation.messages, userMessage]
          }
          : conversation
      )));
    }

    requestAnswer(question, chatId);
  };

  const handleRegenerate = (assistantMessage) => {
    if (requestInFlight.current || !activeChatId) return;
    const question = assistantMessage.question || [...messages]
      .slice(0, messages.findIndex((message) => message.id === assistantMessage.id))
      .reverse()
      .find((message) => message.sender === 'user')?.text;
    if (question) requestAnswer(question, activeChatId, assistantMessage.id);
  };

  const handleRetryLast = () => {
    if (requestInFlight.current || !activeChatId) return;
    const lastQuestion = [...messages].reverse().find((message) => message.sender === 'user')?.text;
    if (lastQuestion) requestAnswer(lastQuestion, activeChatId);
  };

  const handleNewChat = () => {
    if (requestInFlight.current) return;
    setActiveChatId(null);
    setChatError('');
    if (window.innerWidth <= 1050) setNavOpen(false);
  };

  const handleSelectConversation = (conversationId) => {
    setActiveChatId(conversationId);
    setChatError('');
    if (window.innerWidth <= 1050) setNavOpen(false);
  };

  const handleClearChat = () => {
    if (!activeChatId || requestInFlight.current) return;
    setConversations((current) => current.filter((conversation) => conversation.id !== activeChatId));
    setActiveChatId(null);
    setChatError('');
  };

  const handleUploadSuccess = async (file) => {
    const uploaded = await uploadDocument(file);
    setBackendOnline(true);
    const docsData = await fetchDocuments();
    setDocuments(docsData.documents || []);
    setIndexedCount(docsData.indexed_count || 0);
    notify('Document uploaded. Indexing has started.');
    return uploaded;
  };

  const handleRefreshDocuments = async () => {
    setDocLoading(true);
    try {
      const docsData = await fetchDocuments();
      setDocuments(docsData.documents || []);
      setIndexedCount(docsData.indexed_count || 0);
      setBackendOnline(true);
    } catch (error) {
      notify(error.message || 'Could not refresh documents.', 'error');
      throw error;
    } finally {
      setDocLoading(false);
    }
  };

  const handleReprocess = async (documentId) => {
    await reprocessDocument(documentId);
    await handleRefreshDocuments();
    notify('Document reprocessing started.');
  };

  const handleDelete = async (documentId) => {
    await deleteDocument(documentId);
    await handleRefreshDocuments();
    notify('Document deleted and index refreshed.');
  };

  const handleOpenPagePreview = (documentId, documentName, pageNumber) => {
    setPreviewModal({
      isOpen: true,
      documentId,
      documentName,
      pageNumber: pageNumber || 1
    });
  };

  const openDocumentLibrary = () => {
    setDocumentsOpen(true);
    if (window.innerWidth <= 1050) setNavOpen(false);
  };

  const shownModel = activeModel || 'Local AI assistant';
  const selectedChatLoading = chatLoading && processingChatId === activeChatId;

  return (
    <div className="app-container">
      <header className="topbar">
        <button
          className="icon-button mobile-menu-button"
          onClick={() => setNavOpen((open) => !open)}
          aria-label={navOpen ? 'Close navigation' : 'Open navigation'}
        >
          {navOpen ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
        </button>
        <div className="topbar-context">
          <span className="topbar-eyebrow">STUDENT SERVICES</span>
          <span className="topbar-title">Policy workspace</span>
        </div>
        <div className="topbar-actions">
          <span className={`connection-indicator${backendOnline ? ' is-online' : ''}`}>
            <span className="connection-dot" />
            {backendOnline ? 'System online' : 'Reconnecting'}
          </span>
          <button
            className={`btn btn-secondary btn-sm docs-toggle${documentsOpen ? ' is-active' : ''}`}
            onClick={() => setDocumentsOpen((open) => !open)}
            aria-expanded={documentsOpen}
            title="Toggle document library"
          >
            <BookOpen size={15} />
            <span>Document library</span>
            <span className="topbar-count">{documents.length}</span>
          </button>
        </div>
      </header>

      {!backendOnline && (
        <div className="offline-banner" role="status">
          <AlertTriangle size={16} />
          <span>Unable to reach the policy service. Your current conversation is preserved.</span>
          <button className="btn btn-ghost btn-sm" onClick={loadInitialData}>Retry connection</button>
        </div>
      )}

      <main className={`workspace${navOpen ? '' : ' nav-collapsed'}${documentsOpen ? '' : ' docs-collapsed'}`}>
        <aside className={`left-nav${navOpen ? ' left-nav--open' : ' left-nav--closed'}`} aria-label="Main navigation">
          <div className="brand-lockup">
            <div className="brand-mark"><GraduationCap size={21} /></div>
            <div className="brand-copy">
              <span className="brand-title">Policy Assistant</span>
              <span className="brand-subtitle">University services</span>
            </div>
          </div>

          <button className="new-chat-button" onClick={handleNewChat} disabled={chatLoading}>
            <Plus size={16} />
            <span>New conversation</span>
          </button>

          <div className="nav-section">
            <div className="nav-section-heading">
              <span>Recent conversations</span>
              <span className="nav-count">{conversations.length}</span>
            </div>
            <div className="conversation-list">
              {conversations.length === 0 ? (
                <p className="nav-empty">Your conversations will appear here.</p>
              ) : conversations.slice(0, 12).map((conversation) => (
                <button
                  key={conversation.id}
                  className={`conversation-link${conversation.id === activeChatId ? ' is-current' : ''}`}
                  onClick={() => handleSelectConversation(conversation.id)}
                  title={conversation.title}
                >
                  <MessageSquareText size={15} />
                  <span>{conversation.title}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="nav-bottom">
            <button className="nav-action" onClick={openDocumentLibrary}>
              <FileText size={16} />
              <span>Document library</span>
              <span className="nav-count">{documents.length}</span>
            </button>
            <button className="nav-action" onClick={() => setSettingsOpen(true)}>
              <Settings size={16} />
              <span>System status</span>
            </button>
            <div className="nav-profile">
              <div className="profile-avatar"><GraduationCap size={17} /></div>
              <div className="profile-copy">
                <span>University Policy AI</span>
                <span>{shownModel}</span>
              </div>
            </div>
          </div>
        </aside>

        {navOpen && (
          <button
            className="nav-backdrop"
            aria-label="Close navigation"
            onClick={() => setNavOpen(false)}
          />
        )}

        <section className="chat-workspace" aria-label="Policy chat">
          <ChatWindow
            messages={messages}
            loading={selectedChatLoading}
            requestPending={chatLoading}
            error={chatError}
            onSendMessage={handleSendMessage}
            onClearChat={handleClearChat}
            onRetryLast={handleRetryLast}
            onRegenerate={handleRegenerate}
            onOpenPagePreview={handleOpenPagePreview}
          />
        </section>

        {documentsOpen && (
          <aside className="document-panel" aria-label="Document library">
            <div className="document-panel-header">
              <div>
                <span className="panel-kicker">KNOWLEDGE BASE</span>
                <h2>Policy documents</h2>
                <p>{indexedCount} of {documents.length} documents indexed</p>
              </div>
              <button
                className="icon-button mobile-doc-close"
                onClick={() => setDocumentsOpen(false)}
                aria-label="Close document library"
              >
                <X size={18} />
              </button>
            </div>
            <div className="document-panel-content">
              <DocumentUpload onUploadSuccess={handleUploadSuccess} />
              <div className="panel-divider" />
              <DocumentList
                documents={documents}
                loading={docLoading}
                onRefresh={handleRefreshDocuments}
                onReprocess={handleReprocess}
                onDelete={handleDelete}
                onOpenPagePreview={handleOpenPagePreview}
              />
            </div>
          </aside>
        )}
      </main>

      {toast && (
        <div className={`toast toast--${toast.type}`} role="status">
          <span className="toast-indicator" />
          {toast.message}
          <button className="icon-button toast-close" onClick={() => setToast(null)} aria-label="Dismiss notification">
            <X size={15} />
          </button>
        </div>
      )}

      {settingsOpen && (
        <div className="modal-overlay" onClick={() => setSettingsOpen(false)}>
          <section
            className="modal-box settings-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="system-status-title"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="modal-header">
              <div>
                <span className="panel-kicker">APPLICATION</span>
                <h2 id="system-status-title" className="modal-title">System status</h2>
              </div>
              <button className="icon-button" onClick={() => setSettingsOpen(false)} aria-label="Close status">
                <X size={18} />
              </button>
            </div>
            <div className="settings-content">
              <div className="settings-row">
                <span>Policy API</span>
                <strong className={backendOnline ? 'status-text-ok' : 'status-text-error'}>
                  {backendOnline ? 'Connected' : 'Unavailable'}
                </strong>
              </div>
              <div className="settings-row"><span>Answer model</span><strong>{shownModel}</strong></div>
              <div className="settings-row"><span>Indexed documents</span><strong>{indexedCount} / {documents.length}</strong></div>
              <p className="settings-note">Answers are generated from retrieved passages in your indexed university policy documents.</p>
            </div>
          </section>
        </div>
      )}

      <PagePreviewModal
        isOpen={previewModal.isOpen}
        onClose={() => setPreviewModal((previous) => ({ ...previous, isOpen: false }))}
        documentId={previewModal.documentId}
        documentName={previewModal.documentName}
        pageNumber={previewModal.pageNumber}
      />
    </div>
  );
}
