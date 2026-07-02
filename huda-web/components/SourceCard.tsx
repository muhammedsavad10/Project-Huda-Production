"use client";

import React, { useState } from "react";

export interface VerseSource {
  id: string;
  surah_id: number;
  ayah_id: number;
  text_ar: string;
  text_en: string;
}

export interface TafsirSource {
  id: string;
  text: string;
  language: string;
  source_title: string;
}

export interface SourceItem {
  verse: VerseSource;
  tafsirs: TafsirSource[];
}

interface SourceCardProps {
  source: SourceItem;
}

export default function SourceCard({ source }: SourceCardProps) {
  const { verse, tafsirs } = source;
  const [isTafsirOpen, setIsTafsirOpen] = useState(false);

  return (
    <div className="bg-midnight-light border border-slate-800/60 rounded-xl overflow-hidden shadow-lg transition-all duration-300 hover:border-gold-accent/40 hover:shadow-gold-accent/5 my-4">
      {/* Header Panel */}
      <div className="px-5 py-3.5 bg-slate-900/40 border-b border-slate-800/40 flex justify-between items-center">
        <span className="text-xs font-semibold uppercase tracking-wider text-gold-accent">
          Surah {verse.surah_id}:{verse.ayah_id}
        </span>
        <span className="text-xs text-slate-400 font-medium">Quranic Reference</span>
      </div>

      {/* Main Content */}
      <div className="p-5 space-y-4">
        {/* Arabic Text (dir="rtl") */}
        <div 
          className="text-right font-amiri text-2xl sm:text-3xl leading-relaxed text-gold-light tracking-wide pt-2"
          dir="rtl"
        >
          {verse.text_ar}
        </div>

        {/* Translation */}
        <div className="text-sm sm:text-base text-slate-300 leading-relaxed font-sans border-l-2 border-slate-700/80 pl-4 py-1">
          {verse.text_en}
        </div>
      </div>
    </div>
  );
}
