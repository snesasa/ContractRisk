import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getContracts, deleteContract } from '../services/api';

export default function ContractsHistoryPage() {
  const [contracts, setContracts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadContracts = () => {
    setLoading(true);
    getContracts()
      .then((data) => {
        setContracts(data);
        setLoading(false);
      })
      .catch(() => {
        setError('Failed to load past contracts.');
        setLoading(false);
      });
  };

  useEffect(() => {
    loadContracts();
  }, []);

  const handleDelete = async (contractId) => {
    try {
      await deleteContract(contractId);
      setContracts((prev) => prev.filter((c) => c.id !== contractId));
    } catch {
      setError('Failed to delete contract.');
    }
  };

  const formatDate = (dateStr) => {
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="max-w-5xl mx-auto pb-16">
      <div className="flex items-center justify-between mb-8 pb-4 border-b border-[#e5e7eb]">
        <div>
          <h1 className="text-2xl font-serif font-bold text-[#0a192f]">Previously Analyzed Contracts</h1>
          <p className="text-xs text-[#627d98] mt-1">Review historical contract classifications and identified risks.</p>
        </div>
        <Link
          to="/"
          className="px-4 py-2 bg-[#0a192f] text-white rounded text-xs font-medium hover:bg-[#102a43] transition-colors"
        >
          + Upload New Contract
        </Link>
      </div>

      {loading ? (
        <div className="p-12 text-center text-sm text-[#627d98]">Loading past contracts...</div>
      ) : error ? (
        <div className="p-4 bg-red-50 text-xs text-red-700 rounded border border-red-200">{error}</div>
      ) : contracts.length === 0 ? (
        <div className="text-center py-16 bg-white border border-[#e5e7eb] rounded-lg">
          <p className="text-sm font-medium text-[#0a192f] mb-1">No contracts analyzed yet</p>
          <p className="text-xs text-[#627d98] mb-5">Upload your first PDF agreement to begin analysis.</p>
          <Link
            to="/"
            className="px-4 py-2 border border-[#b8903c] text-[#7e5727] bg-[#fbf9f1] rounded text-xs font-medium hover:bg-[#f5f0db]"
          >
            Upload Contract
          </Link>
        </div>
      ) : (
        <div className="bg-white border border-[#e5e7eb] rounded-lg overflow-hidden shadow-sm">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-[#f8f9fa] border-b border-[#e5e7eb] text-[11px] font-semibold text-[#486581] uppercase tracking-wider">
                <th className="py-3 px-4">Filename</th>
                <th className="py-3 px-4">Upload Date</th>
                <th className="py-3 px-4">Pages</th>
                <th className="py-3 px-4">Clauses</th>
                <th className="py-3 px-4">Risks Found</th>
                <th className="py-3 px-4">Overall Risk</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#e5e7eb] text-xs">
              {contracts.map((c) => (
                <tr key={c.id} className="hover:bg-[#fbfbf9] transition-colors">
                  <td className="py-3.5 px-4 font-medium text-[#0a192f] max-w-xs truncate">
                    {c.original_filename}
                  </td>
                  <td className="py-3.5 px-4 text-[#627d98] whitespace-nowrap">
                    {formatDate(c.upload_timestamp)}
                  </td>
                  <td className="py-3.5 px-4 text-[#486581]">{c.total_pages}</td>
                  <td className="py-3.5 px-4 text-[#486581]">{c.total_clauses}</td>
                  <td className="py-3.5 px-4">
                    <span className="font-semibold text-[#0a192f]">{c.total_risks}</span>
                    {c.high_risk_count > 0 && (
                      <span className="ml-1 text-[10px] text-red-600">({c.high_risk_count} high)</span>
                    )}
                  </td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`inline-block px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider ${
                        c.overall_risk_level === 'high'
                          ? 'bg-red-50 text-red-700 border border-red-200'
                          : c.overall_risk_level === 'medium'
                          ? 'bg-amber-50 text-amber-700 border border-amber-200'
                          : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      }`}
                    >
                      {c.overall_risk_level}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-right whitespace-nowrap space-x-3">
                    <Link
                      to={`/contracts/${c.id}`}
                      className="text-xs text-[#0a192f] hover:text-[#b8903c] font-medium underline"
                    >
                      View Report
                    </Link>
                    <button
                      onClick={() => handleDelete(c.id)}
                      className="text-xs text-[#829ab1] hover:text-red-600 transition-colors"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
