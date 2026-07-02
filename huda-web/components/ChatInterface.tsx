"use client";

import React, { useState, useEffect, useRef } from "react";
import MessageBubble, { Message } from "./MessageBubble";

export default function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [language, setLanguage] = useState("en"); // default language preference
  const [isMounted, setIsMounted] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Prevent hydration mismatch
  useEffect(() => {
    setIsMounted(true);
    // Starter greeting
    setMessages([
      {
        id: "welcome",
        sender: "ai",
        text: "Assalamu Alaikum. I am **Huda**, your Islamic Knowledge and RAG-powered assistant. I can help retrieve verses from the Noble Quran and display their classical Tafsir commentaries. How can I guide your reflections today?",
      },
    ]);
  }, []);

  // Auto scroll to bottom
  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isLoading]);

  // Adjust input textarea height dynamically
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        200
      )}px`;
    }
  }, [inputValue]);

  const handleSend = async (textToSend: string) => {
    if (!textToSend.trim() || isLoading) return;

    const userMessageId = Date.now().toString();
    const newUserMessage: Message = {
      id: userMessageId,
      sender: "user",
      text: textToSend,
    };

    const aiMessageId = (Date.now() + 1).toString();
    const initialAiMessage: Message = {
      id: aiMessageId,
      sender: "ai",
      text: "",
      sources: [],
      intent_detected: "",
    };

    setMessages((prev) => [...prev, newUserMessage, initialAiMessage]);
    setInputValue("");
    setIsLoading(true);

    let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;

    try {
      const response = await fetch("http://localhost:8000/api/v1/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          query: textToSend,
          language: language,
        }),
      });

      if (!response.ok) {
        throw new Error(`Server error: ${response.status}`);
      }

      if (!response.body) {
        throw new Error("Response body is not available for streaming");
      }

      reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let partialChunk = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value, { stream: true });
        const streamData = partialChunk + chunk;

        // Split messages by SSE event separator
        const parts = streamData.split("\n\n");
        partialChunk = parts.pop() || "";

        for (const part of parts) {
          const cleanPart = part.trim();
          if (!cleanPart.startsWith("data: ")) continue;

          try {
            const rawJson = cleanPart.substring(6); // strip "data: "
            const parsed = JSON.parse(rawJson);

            if (parsed.type === "metadata") {
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === aiMessageId
                    ? {
                        ...msg,
                        intent_detected: parsed.intent,
                        sources: parsed.sources,
                      }
                    : msg
                )
              );
            } else if (parsed.type === "text") {
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === aiMessageId
                    ? {
                        ...msg,
                        text: msg.text + parsed.content,
                      }
                    : msg
                )
              );
            }
          } catch (jsonErr) {
            console.error("Failed to parse SSE JSON chunk:", cleanPart, jsonErr);
          }
        }
      }
    } catch (error) {
      console.error("Failed to fetch response:", error);
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === aiMessageId
            ? {
                ...msg,
                text: "An error occurred while connecting to the Huda streaming service. Please verify the backend is running locally at `http://localhost:8000` and try again.",
              }
            : msg
        )
      );
    } finally {
      if (reader) {
        try {
          reader.releaseLock();
        } catch (lockErr) {
          console.error("Failed to release reader lock:", lockErr);
        }
      }
      setIsLoading(false);
      // Refocus textarea after sending
      setTimeout(() => textareaRef.current?.focus(), 50);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend(inputValue);
    }
  };

  const starterPrompts = [
    { label: "Patience in Quran", query: "What does the Quran say about patience?" },
    { label: "Ayatul Kursi tafsir", query: "Explain Surah 2 Ayah 255" },
    { label: "Spiritual Anxiety", query: "I feel anxious and overwhelmed, what verse can I read?" },
    { label: "Malayalam 103 Tafsir", query: "Malayalam tafsir of Surah 103 Ayah 1" },
  ];

  if (!isMounted) {
    return (
      <div className="flex-1 flex items-center justify-center bg-midnight text-slate-400">
        <div className="animate-pulse text-sm">Initializing Huda Portal...</div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-midnight relative max-w-5xl mx-auto w-full px-4 py-4 md:py-6">
      
      {/* Settings / Controls */}
      <div className="flex justify-between items-center pb-4 border-b border-slate-800/80 mb-4 select-none">
        <div className="flex items-center space-x-2">
          <div className="w-2.5 h-2.5 rounded-full bg-gold-accent animate-ping" />
          <span className="text-xs font-semibold tracking-widest text-slate-400 uppercase">
            Huda Knowledge Base
          </span>
        </div>
        
        {/* Language preference selector */}
        <div className="flex items-center space-x-1.5 bg-midnight-light border border-slate-800 px-2.5 py-1 rounded-lg">
          <label className="text-[10px] text-slate-500 uppercase font-mono tracking-wider">
            Translation:
          </label>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="bg-transparent text-xs text-gold-light focus:outline-none cursor-pointer border-none font-medium p-0"
          >
            <option value="en" className="bg-midnight-light text-slate-200">English</option>
            <option value="ml" className="bg-midnight-light text-slate-200">Malayalam</option>
          </select>
        </div>
      </div>

      {/* Messages Stream Container */}
      <div className="flex-1 overflow-y-auto pr-1 md:pr-2 mb-4 space-y-4">
        {messages.length === 1 && (
          <div className="my-8 md:my-12 text-center max-w-md mx-auto space-y-6">
            <h2 className="text-xl md:text-2xl font-bold text-gold-light tracking-wide font-sans">
              Discover Light & Clarity
            </h2>
            <p className="text-xs md:text-sm text-slate-400 leading-relaxed">
              Explore thematic queries, lookup exact Surahs and Ayahs, or seek emotional solace guided by verified scriptural sources.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
              {starterPrompts.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSend(prompt.query)}
                  className="p-3 text-xs text-slate-350 bg-midnight-light hover:bg-slate-900 border border-slate-800 hover:border-gold-accent/40 rounded-xl transition-all duration-200 text-left focus:outline-none"
                >
                  {prompt.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}

        {/* Pulsing reflecting state indicator */}
        {isLoading && (
          <div className="flex items-center space-x-3 text-slate-400 py-4 pl-3 select-none">
            <div className="flex space-x-1">
              <span className="w-2 h-2 rounded-full bg-gold-accent animate-bounce [animation-delay:-0.3s]"></span>
              <span className="w-2 h-2 rounded-full bg-gold-accent animate-bounce [animation-delay:-0.15s]"></span>
              <span className="w-2 h-2 rounded-full bg-gold-accent animate-bounce"></span>
            </div>
            <span className="text-xs italic tracking-wide text-slate-400 animate-pulse">
              Huda is reflecting...
            </span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Chat Input Box */}
      <div className="border border-slate-800/80 bg-midnight-light rounded-2xl p-2.5 shadow-xl transition-all duration-300 focus-within:border-gold-accent/50 focus-within:shadow-gold-accent/5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend(inputValue);
          }}
          className="flex items-end gap-2.5"
        >
          <textarea
            ref={textareaRef}
            rows={1}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Search topics, ask for guidance, or reference a verse (e.g. 2:255)..."
            className="flex-1 bg-transparent py-2 px-3 text-sm sm:text-base text-sand-cream placeholder-slate-500 focus:outline-none resize-none min-h-[40px] max-h-[200px]"
            style={{ overflowY: "auto" }}
          />

          <button
            type="submit"
            disabled={!inputValue.trim() || isLoading}
            className={`p-2.5 rounded-xl transition-all duration-200 focus:outline-none flex items-center justify-center shrink-0 ${
              inputValue.trim() && !isLoading
                ? "bg-gold-accent hover:bg-gold-light text-midnight shadow-md shadow-gold-accent/15 cursor-pointer"
                : "bg-slate-900 border border-slate-800 text-slate-600 cursor-not-allowed"
            }`}
            title="Send message"
          >
            <svg
              className="w-4.5 h-4.5 transform rotate-90"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2.5}
                d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8"
              />
            </svg>
          </button>
        </form>
      </div>

      {/* Footer Branding */}
      <div className="text-[10px] text-center text-slate-600 pt-3 select-none">
        Citations compiled using verified Tafsir commentaries.
      </div>
    </div>
  );
}
