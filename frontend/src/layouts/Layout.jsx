import React from 'react';
import { Link, useLocation } from 'react-router-dom';

export default function Layout({ children }) {
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col bg-[#fbfbf9] text-[#0a192f]">
      {/* Top Header */}
      <header className="border-b border-[#e5e7eb] bg-white sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center space-x-3 group">
            <div className="w-8 h-8 rounded border border-[#b8903c] flex items-center justify-center bg-[#fbf9f1] text-[#9d742e] font-serif font-bold text-sm tracking-widest">
              CR
            </div>
            <div>
              <span className="font-serif font-bold text-lg tracking-tight text-[#0a192f]">
                ContractRisk<span className="text-[#b8903c]">AI</span>
              </span>
              <span className="hidden sm:inline-block ml-3 px-2 py-0.5 text-[10px] tracking-wider uppercase font-semibold text-[#486581] bg-[#f0f4f8] rounded">
                Legal Analysis
              </span>
            </div>
          </Link>

          <nav className="flex items-center space-x-6 text-sm font-medium">
            <Link
              to="/"
              className={`transition-colors py-1 ${
                location.pathname === '/'
                  ? 'text-[#0a192f] border-b-2 border-[#b8903c] font-semibold'
                  : 'text-[#627d98] hover:text-[#0a192f]'
              }`}
            >
              Analyze Contract
            </Link>
            <Link
              to="/history"
              className={`transition-colors py-1 ${
                location.pathname === '/history'
                  ? 'text-[#0a192f] border-b-2 border-[#b8903c] font-semibold'
                  : 'text-[#627d98] hover:text-[#0a192f]'
              }`}
            >
              Past Contracts
            </Link>
          </nav>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10">
        {children}
      </main>

      {/* Refined Legal Tech Footer */}
      <footer className="border-t border-[#e5e7eb] bg-white py-6">
        <div className="max-w-6xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between text-xs text-[#627d98]">
          <div className="flex items-center space-x-2">
            <span className="font-serif font-semibold text-[#0a192f]">ContractRiskAI</span>
            <span>— Contract Risk Identification & Explanation System</span>
          </div>
          <div className="mt-3 sm:mt-0 text-[11px] text-[#829ab1]">
            Informational legal-tech tool. Not legal advice.
          </div>
        </div>
      </footer>
    </div>
  );
}
