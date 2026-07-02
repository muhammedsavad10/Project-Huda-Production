import ChatInterface from "../components/ChatInterface";

export default function Home() {
  return (
    <div className="flex flex-col min-h-screen bg-midnight text-sand-cream">
      {/* Header Bar */}
      <header className="sticky top-0 z-15 bg-midnight/90 backdrop-blur-md border-b border-slate-900 px-6 py-4 flex items-center justify-between shadow-sm select-none">
        <div className="flex items-center space-x-3">
          {/* Logo Icon */}
          <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-gold-accent to-gold-light flex items-center justify-center shadow-md shadow-gold-accent/10">
            <span className="text-midnight font-bold font-sans text-lg tracking-wider">H</span>
          </div>
          <div>
            <h1 className="text-md sm:text-lg font-bold tracking-wide text-sand-cream font-sans">
              Huda
            </h1>
            <p className="text-[9px] text-slate-500 uppercase tracking-widest leading-none font-medium">
              Quranic AI Guide
            </p>
          </div>
        </div>

        {/* Action Link/Badge */}
        <div className="flex items-center space-x-3 text-xs">
          <span className="bg-slate-900/60 border border-slate-800 text-slate-400 px-2.5 py-1 rounded-full font-semibold uppercase tracking-wider font-mono">
            v1.0.0 (RAG)
          </span>
        </div>
      </header>

      {/* Main Interactive Interface Container */}
      <main className="flex-1 flex flex-col overflow-hidden">
        <ChatInterface />
      </main>
    </div>
  );
}
