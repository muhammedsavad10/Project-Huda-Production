"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import SourceCard, { SourceItem } from "./SourceCard";

export interface Message {
  id: string;
  sender: "user" | "ai";
  text: string;
  sources?: SourceItem[];
  intent_detected?: string;
}

interface MessageBubbleProps {
  message: Message;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.sender === "user";

  return (
    <div className={`flex w-full flex-col ${isUser ? "items-end" : "items-start"} mb-6 animate-fade-in`}>
      {/* Bubble Container */}
      <div
        className={`max-w-[85%] sm:max-w-[75%] rounded-2xl px-5 py-4 shadow-sm text-sm sm:text-base leading-relaxed ${
          isUser
            ? "bg-midnight-light border border-slate-800 text-sand-cream rounded-tr-none"
            : "bg-transparent text-slate-200"
        }`}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.text}</p>
        ) : (
          <div className="space-y-3">
            {/* AI Synthesized Markdown Content */}
            <ReactMarkdown
              components={{
                p: ({ children }) => <p className="mb-2 last:mb-0 text-slate-200">{children}</p>,
                ul: ({ children }) => <ul className="list-disc pl-5 mb-2.5 space-y-1 text-slate-350">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal pl-5 mb-2.5 space-y-1 text-slate-350">{children}</ol>,
                li: ({ children }) => <li className="text-slate-300">{children}</li>,
                strong: ({ children }) => {
                  const text = typeof children === "string" ? children : (Array.isArray(children) ? children.join("") : "");
                  const isArabic = /[\u0600-\u06FF]/.test(text);
                  if (isArabic) {
                    return (
                      <strong 
                        dir="rtl" 
                        className="font-amiri text-2xl sm:text-3xl block text-right leading-relaxed text-gold-light tracking-wide py-2 font-normal"
                      >
                        {children}
                      </strong>
                    );
                  }
                  return <strong className="font-bold text-gold-accent">{children}</strong>;
                },
                em: ({ children }) => <em className="italic text-slate-350">{children}</em>,
                h1: ({ children }) => <h1 className="text-lg font-bold text-gold-light border-b border-slate-800 pb-1 mt-3 mb-2">{children}</h1>,
                h2: ({ children }) => <h2 className="text-base font-bold text-gold-light mt-3 mb-2">{children}</h2>,
                h3: ({ children }) => <h3 className="text-sm font-bold text-gold-light mt-2 mb-1">{children}</h3>,
                code: ({ children }) => <code className="bg-slate-900 px-1 py-0.5 rounded text-gold-accent font-mono text-xs">{children}</code>,
              }}
            >
              {message.text}
            </ReactMarkdown>

            {/* Display Intent Badge (if AI and intent was detected) */}
            {message.intent_detected && (
              <div className="flex flex-wrap items-center gap-1.5 pt-2 text-[10px] text-slate-500 uppercase tracking-wider font-semibold select-none">
                <span>INTENT:</span>
                <span className="bg-slate-900 border border-slate-800 text-slate-400 px-1.5 py-0.5 rounded-md font-mono">
                  {message.intent_detected.replace("_", " ")}
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Render Cited Sources */}
      {!isUser && message.sources && message.sources.length > 0 && (
        <div className="w-full max-w-[85%] sm:max-w-[75%] mt-3 pl-2 sm:pl-4 border-l-2 border-slate-800/80">
          <div className="text-[10px] sm:text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
            Verified References
          </div>
          <div className="space-y-3">
            {message.sources.map((source, index) => (
              <SourceCard key={source.verse.id || index} source={source} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
