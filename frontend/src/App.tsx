import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import { Send, Bot, User, BarChart2, Activity } from 'lucide-react';

interface Message {
  id: string;
  role: 'user' | 'agent';
  content: string;
}

function App() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      role: 'agent',
      content: 'Hello! I am RevPilot, your AI business analyst. Ask me questions about revenue, profit, inventory, or customer metrics, and I will dispatch specialized agents to investigate.'
    }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input.trim()
    };

    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);
    setError(null);

    try {
      // Connect to the FastAPI backend running on port 8000
      const response = await fetch('http://localhost:8000/query', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ question: userMessage.content }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Failed to fetch response');
      }

      if (data.execution_success) {
        setMessages(prev => [...prev, {
          id: (Date.now() + 1).toString(),
          role: 'agent',
          content: data.synthesis_result
        }]);
      } else {
        const errorMsg = data.errors?.workflow || 'An unknown error occurred during workflow execution.';
        setError(`Agent Workflow Error: ${errorMsg}`);
      }

    } catch (err: any) {
      setError(err.message || 'Failed to connect to the RevPilot API. Make sure the backend is running.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as unknown as React.FormEvent);
    }
  };

  return (
    <div className="app-container">
      {/* Sidebar */}
      <div className="sidebar glass">
        <div className="logo-container">
          <BarChart2 color="#3b82f6" size={28} />
          RevPilot
        </div>
        <div style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
          <p style={{ marginBottom: '16px' }}>
            Powered by LangGraph multi-agent orchestration.
          </p>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#10b981' }}>
            <Activity size={16} />
            Backend Connected
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="main-content">
        <div className="chat-container">
          {messages.map((msg) => (
            <div key={msg.id} className={`message ${msg.role}`}>
              <div className="avatar">
                {msg.role === 'user' ? <User size={20} color="#fff" /> : <Bot size={20} color="#fff" />}
              </div>
              <div className="message-bubble glass">
                {msg.role === 'agent' ? (
                  <ReactMarkdown>{msg.content}</ReactMarkdown>
                ) : (
                  msg.content
                )}
              </div>
            </div>
          ))}
          
          {isLoading && (
            <div className="message agent">
              <div className="avatar">
                <Bot size={20} color="#fff" />
              </div>
              <div className="message-bubble glass" style={{ display: 'flex', alignItems: 'center', minHeight: '48px' }}>
                <div className="typing-indicator">
                  <div className="typing-dot"></div>
                  <div className="typing-dot"></div>
                  <div className="typing-dot"></div>
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="input-container">
          {error && <div className="error-msg" style={{ marginBottom: '12px' }}>{error}</div>}
          <form className="input-box glass" onSubmit={handleSubmit}>
            <textarea
              className="input-field"
              placeholder="Ask about revenue changes, profit margins, or inventory..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              style={{ minHeight: '24px' }}
            />
            <button 
              type="submit" 
              className="send-btn"
              disabled={!input.trim() || isLoading}
            >
              <Send size={20} />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

export default App;
