import React, { useState, useRef, useEffect } from 'react';
import { Send, Sparkles, User, Bot, RefreshCw, Paintbrush } from 'lucide-react';

export default function RenovationChat({
  onSendMessage,
  onApplyChatChanges,
  onRenderNewDesign,
  messages = [],
  isSending = false
}) {
  const [input, setInput] = useState("");
  const chatEndRef = useRef(null);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isSending) return;
    onSendMessage(input);
    setInput("");
  };

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-2xl p-4 shadow-sm flex flex-col h-[480px]">
      <div className="flex items-center gap-2 pb-3 border-b border-gray-100 dark:border-zinc-800 mb-3">
        <Sparkles className="w-5 h-5 text-blue-600 dark:text-blue-400 animate-pulse" />
        <div>
          <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm">
            AI Renovation Copilot
          </h3>
          <p className="text-[10px] text-gray-400">
            Tell the AI how you want to adjust your plan
          </p>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-3 pr-1 scrollbar-thin">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center text-gray-400 p-4">
            <Bot className="w-10 h-10 mb-2 stroke-[1.5] text-gray-300" />
            <p className="text-xs">
              "Try saying: 'Make it cheaper but don't reduce storage' or 'Upgrade my style to luxury design.'"
            </p>
          </div>
        ) : (
          messages.map((msg, index) => {
            const isUser = msg.sender === 'user';
            return (
              <div
                key={index}
                className={`flex gap-2.5 max-w-[85%] ${isUser ? 'ml-auto flex-row-reverse' : 'mr-auto'}`}
              >
                {/* Avatar */}
                <div className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs ${
                  isUser ? 'bg-zinc-900 text-white dark:bg-zinc-200 dark:text-black' : 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300'
                }`}>
                  {isUser ? <User className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5" />}
                </div>

                {/* Bubble */}
                <div className="space-y-2">
                  <div className={`p-3 rounded-2xl text-xs leading-relaxed ${
                    isUser 
                      ? 'bg-zinc-900 dark:bg-zinc-800 text-white rounded-tr-none' 
                      : 'bg-gray-100 dark:bg-zinc-950 text-gray-800 dark:text-zinc-200 border border-gray-100 dark:border-zinc-800 rounded-tl-none'
                  }`}>
                    {msg.text}
                  </div>

                  {/* Actions underneath if proposal exists */}
                  {!isUser && msg.proposal && (
                    <div className="flex flex-col gap-1.5 p-2.5 bg-blue-50/55 dark:bg-zinc-950 rounded-xl border border-blue-100/50 dark:border-zinc-800 text-[11px]">
                      <span className="font-semibold text-blue-800 dark:text-blue-400">Proposed Adjustments:</span>
                      <div className="space-y-0.5 text-gray-500 font-mono">
                        {msg.proposal.budget !== undefined && (
                          <div>Budget: ₹{msg.proposal.budget.toLocaleString()}</div>
                        )}
                        {msg.proposal.style && (
                          <div>Style: {msg.proposal.style}</div>
                        )}
                        {Array.isArray(msg.proposal.adds) && msg.proposal.adds.length > 0 && (
                          <div>
                            Adding: {msg.proposal.adds.map(a => (typeof a === 'string' ? a : a.name)).join(', ')}
                          </div>
                        )}
                      </div>
                      
                      <div className="flex gap-2 mt-2">
                        <button
                          onClick={() => onApplyChatChanges(msg.proposal)}
                          className="flex-1 bg-white hover:bg-gray-50 dark:bg-zinc-900 dark:hover:bg-zinc-800 border border-gray-200 dark:border-zinc-700 text-gray-700 dark:text-zinc-300 py-1.5 rounded-lg font-bold flex items-center justify-center gap-1 active:scale-95 transition-all text-[10px]"
                        >
                          <RefreshCw className="w-3 h-3 text-blue-500" />
                          Apply Changes
                        </button>
                        <button
                          onClick={() => {
                            onApplyChatChanges(msg.proposal);
                            onRenderNewDesign(msg.proposal);
                          }}
                          className="flex-1 bg-blue-600 hover:bg-blue-700 text-white py-1.5 rounded-lg font-bold flex items-center justify-center gap-1 active:scale-95 transition-all text-[10px]"
                        >
                          <Paintbrush className="w-3 h-3" />
                          Render Design
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
        {isSending && (
          <div className="flex gap-2 max-w-[85%] mr-auto">
            <div className="w-7 h-7 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center">
              <Bot className="w-3.5 h-3.5" />
            </div>
            <div className="p-3 bg-gray-100 dark:bg-zinc-950 text-gray-400 border border-gray-100 dark:border-zinc-800 rounded-2xl rounded-tl-none text-xs flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Input form */}
      <form onSubmit={handleSubmit} className="mt-3 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask AI copilot to adjust plan..."
          className="flex-1 px-3 py-2 border border-gray-200 dark:border-zinc-700 rounded-xl bg-gray-50 dark:bg-zinc-950 text-gray-800 dark:text-zinc-200 text-xs sm:text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
        <button
          type="submit"
          disabled={!input.trim() || isSending}
          className="bg-blue-600 hover:bg-blue-700 text-white p-2 rounded-xl active:scale-95 transition-all disabled:opacity-50 flex items-center justify-center"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>
    </div>
  );
}
