"use client";

import React from 'react';
import { useRouter } from 'next/navigation';

export default function PublicHeader() {
  const router = useRouter();

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 backdrop-blur-glass bg-theme-dark-primary/80 border-b border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between items-center h-16">
          <div className="flex items-center gap-2">
            <span className="text-3xl">⚡</span>
            <span className="text-2xl font-bold theme-text-gradient">EDG-IA</span>
          </div>
          <div className="hidden md:flex items-center gap-8">
            <a href="#features" className="text-gray-300 hover:text-white transition-colors">Features</a>
            <a href="#solutions" className="text-gray-300 hover:text-white transition-colors">Solutions</a>
            <a href="#technology" className="text-gray-300 hover:text-white transition-colors">Technology</a>
            <a href="#contact" className="text-gray-300 hover:text-white transition-colors">Contact</a>
            <button 
              onClick={() => router.push('/login')}
              className="theme-btn-primary"
            >
              Sign In
            </button>
          </div>
        </div>
      </div>
    </nav>
  );
}
