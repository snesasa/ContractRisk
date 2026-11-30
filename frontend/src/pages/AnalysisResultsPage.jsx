import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getContract, explainRisk, getAnalysisStatus, analyzeContract } from '../services/api';

export default function AnalysisResultsPage() {
  const { id } = useParams();
  const [contract, setContract] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedRisk, setSelectedRisk] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [loadingExplanation, setLoadingExplanation] = useState(false);
  const [explanationError, setExplanationError] = useState(null);
  const [expandedClauses, setExpandedClauses] = useState({});
  const [activeTab, setActiveTab] = useState('risks');
  const triggeredAnalysisRef = useRef(false);

  const loadContractData = async (showSpinner = false) => {
    if (showSpinner) setLoading(true);
    try {
      const data = await getContract(id);
      setContract(data);
      setLoading(false);
      return data;
    } catch (err) {
      setError('Failed to load contract details.');
      setLoading(false);
      return null;
    }
  };

  useEffect(() => {
    triggeredAnalysisRef.current = false;
    loadContractData(true);
  }, [id]);

  // Poll extraction & analysis status until completed/failed
  useEffect(() => {
    if (!contract) return;

    const needsExtraction =
      contract.processing_status === 'uploaded' || contract.processing_status === 'processing';
    const needsAutoAnalyze =
      contract.processing_status === 'completed' &&
      contract.analysis_status === 'pending' &&
      !triggeredAnalysisRef.current;
    const isAnalyzing = contract.analysis_status === 'analyzing';

    if (needsAutoAnalyze) {
      triggeredAnalysisRef.current = true;
      analyzeContract(id)
        .then(() => loadContractData(false))
        .catch(() => loadContractData(false));
      return;
    }

    if (!needsExtraction && !isAnalyzing) return;

    const timer = setInterval(async () => {
      try {
        const statusData = await getAnalysisStatus(id);
        if (
          statusData.processing_status !== contract.processing_status ||
          statusData.analysis_status !== contract.analysis_status
        ) {
          await loadContractData(false);
        }
      } catch {
        // ignore transient polling errors
      }
    }, 1500);

    return () => clearInterval(timer);
  }, [contract, id]);

  const handleManualReanalyze = async () => {
    try {
      await analyzeContract(id);
      await loadContractData(false);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to start analysis.');
    }
  };

  const toggleClauseExpand = (clauseId) => {
    setExpandedClauses((prev) => ({
      ...prev,
      [clauseId]: !prev[clauseId],
    }));
  };

  const handleOpenExplanation = async (risk) => {
    setSelectedRisk(risk);
    setExplanation(null);
    setExplanationError(null);
    setLoadingExplanation(true);

    try {
      const expData = await explainRisk(risk.id);
      setExplanation(expData);
    } catch (err) {
      setExplanationError(
        err.response?.data?.detail ||
          'Failed to generate explanation. Please ensure the local AI service is running.'
      );
    } finally {
      setLoadingExplanation(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 text-center">
        <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#0a192f] mb-4"></div>
        <p className="text-sm text-[#486581]">Loading contract analysis...</p>
      </div>
    );
  }

  if (error || !contract) {
    return (
      <div className="py-12 text-center">
        <div className="p-4 bg-red-50 text-red-700 text-sm max-w-md mx-auto rounded border border-red-200">
          {error || 'Contract not found.'}
        </div>
        <Link to="/" className="inline-block mt-4 text-xs font-semibold text-[#0a192f] underline">
          Return to Contract Upload
        </Link>
      </div>
    );
  }

  const isInProgress =
    contract.processing_status === 'uploaded' ||
    contract.processing_status === 'processing' ||
    contract.analysis_status === 'analyzing' ||
    (contract.processing_status === 'completed' && contract.analysis_status === 'pending');

  return (
    <div className="pb-16 max-w-5xl mx-auto">
      {/* Breadcrumb & Navigation */}
      <div className="mb-6 flex items-center justify-between text-xs text-[#627d98]">
        <Link to="/history" className="hover:text-[#0a192f] flex items-center space-x-1">
          <span>← Back to Contracts List</span>
        </Link>
        <div className="flex items-center space-x-2">
          {contract.processing_status === 'completed' && contract.analysis_status !== 'analyzing' && (
            <>
              <a
                href={`/api/contracts/${contract.id}/export?format=pdf`}
                className="px-3 py-1 border border-[#b8903c] bg-[#fbf9f1] text-[#7e5727] rounded text-[11px] font-medium hover:bg-[#f5f0db] transition-colors"
              >
                Download PDF Report
              </a>
              <a
                href={`/api/contracts/${contract.id}/export?format=json`}
                className="px-3 py-1 border border-[#cbd5e1] rounded text-[11px] text-[#0a192f] hover:bg-white transition-colors"
              >
                Export JSON
              </a>
              <button
                onClick={handleManualReanalyze}
                className="px-3 py-1 border border-[#cbd5e1] rounded text-[11px] text-[#0a192f] hover:bg-white transition-colors"
              >
                Re-run Analysis
              </button>
            </>
          )}
          <span className="font-mono text-[11px] text-[#829ab1]">ID: {contract.id.substring(0, 8)}</span>
        </div>
      </div>

      {/* Live Progress Banner */}
      {isInProgress && (
        <div className="mb-6 p-4 bg-[#fbf9f1] border border-[#eadcb3] rounded-lg flex items-center space-x-3">
          <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-[#b8903c]"></div>
          <p className="text-xs text-[#7e5727] font-medium">
            {contract.processing_status !== 'completed'
              ? 'Extracting text and segmenting clauses from PDF...'
              : 'Classifying clauses with fine-tuned BERT and running risk rules...'}
          </p>
        </div>
      )}

      {/* Contract Summary Card */}
      <div className="bg-white border border-[#e5e7eb] rounded-lg p-6 mb-8 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-[#e5e7eb]">
          <div>
            <h1 className="text-xl sm:text-2xl font-serif font-bold text-[#0a192f] mb-1">
              {contract.original_filename}
            </h1>
            <p className="text-xs text-[#627d98]">
              Document Analysis Report • {contract.total_pages} {contract.total_pages === 1 ? 'Page' : 'Pages'}
            </p>
          </div>

          <div className="flex items-center space-x-3">
            <div className="text-right">
              <span className="text-[11px] uppercase tracking-wider text-[#627d98] block">Overall Risk</span>
              <span
                className={`inline-block mt-0.5 px-2.5 py-0.5 rounded text-xs font-semibold uppercase tracking-wider ${
                  contract.overall_risk_level === 'high'
                    ? 'bg-red-50 text-red-700 border border-red-200'
                    : contract.overall_risk_level === 'medium'
                    ? 'bg-amber-50 text-amber-700 border border-amber-200'
                    : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                }`}
              >
                {contract.overall_risk_level}
              </span>
            </div>
          </div>
        </div>

        {/* Analytical Counts */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-4 text-left">
          <div>
            <span className="text-[11px] uppercase tracking-wider text-[#627d98]">Total Clauses</span>
            <p className="text-lg font-semibold text-[#0a192f] mt-0.5">{contract.total_clauses}</p>
          </div>
          <div>
            <span className="text-[11px] uppercase tracking-wider text-[#627d98]">Risky Clauses</span>
            <p className="text-lg font-semibold text-[#0a192f] mt-0.5">{contract.total_risks}</p>
          </div>
          <div>
            <span className="text-[11px] uppercase tracking-wider text-[#627d98]">High / Critical Risks</span>
            <p className="text-lg font-semibold text-red-600 mt-0.5">{contract.high_risk_count}</p>
          </div>
          <div>
            <span className="text-[11px] uppercase tracking-wider text-[#627d98]">Analysis Status</span>
            <p className="text-lg font-semibold text-emerald-600 mt-0.5 capitalize">{contract.analysis_status}</p>
          </div>
        </div>
      </div>

      {/* View Switcher Tabs */}
      <div className="flex items-center space-x-6 border-b border-[#e5e7eb] mb-6 text-xs font-medium">
        <button
          onClick={() => setActiveTab('risks')}
          className={`pb-3 border-b-2 transition-colors ${
            activeTab === 'risks'
              ? 'border-[#b8903c] text-[#0a192f] font-semibold'
              : 'border-transparent text-[#627d98] hover:text-[#0a192f]'
          }`}
        >
          Identified Risky Clauses ({contract.risks.length})
        </button>
        <button
          onClick={() => setActiveTab('clauses')}
          className={`pb-3 border-b-2 transition-colors ${
            activeTab === 'clauses'
              ? 'border-[#b8903c] text-[#0a192f] font-semibold'
              : 'border-transparent text-[#627d98] hover:text-[#0a192f]'
          }`}
        >
          All Extracted Clauses ({contract.clauses.length})
        </button>
      </div>

      {activeTab === 'risks' ? (
        <div className="mb-12">
          {contract.risks.length === 0 ? (
            <div className="bg-white border border-[#e5e7eb] rounded-lg p-8 text-center">
              <p className="text-sm font-medium text-[#0a192f] mb-1">
                {isInProgress ? 'Analyzing contract clauses...' : 'No significant risk patterns flagged'}
              </p>
              <p className="text-xs text-[#627d98]">
                {isInProgress
                  ? 'Results will appear automatically as soon as classification completes.'
                  : 'The extracted clauses did not trigger any default high-risk rules.'}
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {contract.risks.map((risk, idx) => (
                <div
                  key={risk.id}
                  className="bg-white border border-[#e5e7eb] rounded-lg p-5 shadow-sm hover:border-[#cbd5e1] transition-all"
                >
                  <div className="flex items-start justify-between gap-4 mb-2">
                    <div className="flex items-center space-x-2.5 flex-wrap">
                      <span className="text-xs font-mono font-semibold text-[#486581]">
                        {risk.clause_number ? `Clause ${risk.clause_number}` : `Item #${idx + 1}`}
                      </span>
                      <span className="text-[11px] px-2 py-0.5 rounded bg-[#f0f4f8] text-[#102a43] font-medium border border-[#d9e2ec]">
                        {risk.risk_category}
                      </span>
                      <span
                        className={`text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded ${
                          risk.severity === 'high' || risk.severity === 'critical'
                            ? 'bg-red-50 text-red-700 border border-red-200'
                            : risk.severity === 'medium'
                            ? 'bg-amber-50 text-amber-700 border border-amber-200'
                            : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        }`}
                      >
                        {risk.severity} Severity
                      </span>
                    </div>

                    <button
                      onClick={() => handleOpenExplanation(risk)}
                      className="text-xs font-semibold text-[#7e5727] bg-[#fbf9f1] border border-[#b8903c] px-3 py-1 rounded hover:bg-[#f5f0db] transition-colors whitespace-nowrap"
                    >
                      Explain Risk →
                    </button>
                  </div>

                  <h3 className="text-sm font-semibold text-[#0a192f] mb-1">{risk.risk_title}</h3>
                  <p className="text-xs text-[#486581] leading-relaxed mb-3">{risk.explanation}</p>

                  {risk.clause_text && (
                    <div className="mt-2 text-xs bg-[#f8f9fa] border-l-2 border-[#b8903c] p-3 rounded-r text-[#334e68]">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[10px] uppercase font-semibold text-[#829ab1]">Original Contract Text</span>
                        <button
                          onClick={() => toggleClauseExpand(risk.id)}
                          className="text-[10px] text-[#486581] hover:underline"
                        >
                          {expandedClauses[risk.id] ? 'Show less' : 'Expand full text'}
                        </button>
                      </div>
                      <p className={`font-mono text-[11px] leading-relaxed ${expandedClauses[risk.id] ? '' : 'line-clamp-2'}`}>
                        {risk.clause_text}
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-3 mb-12">
          {contract.clauses.map((cl, idx) => (
            <div key={cl.id} className="bg-white border border-[#e5e7eb] rounded-lg p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2 mb-2 flex-wrap">
                <div className="flex items-center space-x-2">
                  <span className="text-xs font-mono font-semibold text-[#486581]">
                    {cl.clause_number ? `Clause ${cl.clause_number}` : `Clause #${idx + 1}`}
                  </span>
                  <span className="text-[11px] text-[#829ab1]">Page {cl.page_number}</span>
                  {cl.section_title && (
                    <span className="text-[11px] text-[#627d98]">• {cl.section_title}</span>
                  )}
                </div>
                <div className="flex items-center space-x-2">
                  {cl.predicted_category && (
                    <span className="text-[11px] px-2 py-0.5 rounded bg-[#f0f4f8] text-[#102a43] font-medium border border-[#d9e2ec]">
                      {cl.predicted_category}
                      {cl.confidence != null ? ` (${Math.round(cl.confidence * 100)}%)` : ''}
                    </span>
                  )}
                  {cl.risk_severity && (
                    <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-red-50 text-red-700 border border-red-200">
                      {cl.risk_severity}
                    </span>
                  )}
                </div>
              </div>
              <p className="text-xs text-[#334e68] leading-relaxed font-mono">{cl.clause_text}</p>
            </div>
          ))}
        </div>
      )}

      {/* Focused Qwen3 Clause Explanation Modal */}
      {selectedRisk && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#cbd5e1] rounded-lg max-w-2xl w-full max-h-[90vh] flex flex-col shadow-xl">
            <div className="p-5 border-b border-[#e5e7eb] flex items-center justify-between bg-[#fcfcfb]">
              <div>
                <span className="text-[10px] uppercase tracking-wider text-[#b8903c] font-bold">Clause Analysis</span>
                <h3 className="text-base font-serif font-bold text-[#0a192f]">{selectedRisk.risk_title}</h3>
              </div>
              <button
                onClick={() => setSelectedRisk(null)}
                className="text-[#829ab1] hover:text-[#0a192f] p-1 text-lg leading-none"
              >
                ✕
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6 text-xs text-[#334e68]">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-semibold text-[#0a192f]">Original Clause Text</span>
                  <span className="px-2 py-0.5 rounded bg-[#f0f4f8] text-[#102a43] text-[10px] font-medium border border-[#d9e2ec]">
                    Clause Category: {selectedRisk.risk_category}
                  </span>
                </div>
                <div className="p-3 bg-[#f8f9fa] rounded border border-[#e5e7eb] font-mono text-[11px] leading-relaxed text-[#0a192f]">
                  {selectedRisk.clause_text}
                </div>
              </div>

              {selectedRisk.evidence && (
                <div>
                  <span className="font-semibold text-[#0a192f] block mb-1">Triggering Evidence</span>
                  <p className="p-2.5 bg-red-50/50 border-l-2 border-red-500 text-red-900 text-[11px] rounded-r">
                    {selectedRisk.evidence}
                  </p>
                </div>
              )}

              {loadingExplanation ? (
                <div className="py-8 text-center border-t border-[#e5e7eb]">
                  <div className="inline-block animate-spin rounded-full h-6 w-6 border-b-2 border-[#b8903c] mb-2"></div>
                  <p className="text-xs text-[#627d98]">Generating risk explanation...</p>
                </div>
              ) : explanationError ? (
                <div className="p-3 bg-amber-50 border border-amber-200 text-amber-800 rounded text-xs">
                  {explanationError}
                </div>
              ) : explanation ? (
                <div className="space-y-4 pt-2 border-t border-[#e5e7eb]">
                  <div>
                    <h4 className="font-semibold text-[#0a192f] mb-1">Why this clause was flagged</h4>
                    <p className="leading-relaxed text-[#486581]">{explanation.why_flagged}</p>
                  </div>

                  <div>
                    <h4 className="font-semibold text-[#0a192f] mb-1">What could happen (Hypothetical Dispute Scenario)</h4>
                    <p className="leading-relaxed text-[#486581] p-3 bg-[#fbf9f1] border border-[#eadcb3] rounded">
                      {explanation.hypothetical_scenario}
                    </p>
                  </div>

                  {explanation.possible_consequences && (
                    <div>
                      <h4 className="font-semibold text-[#0a192f] mb-1">Possible Consequences</h4>
                      <p className="leading-relaxed text-[#486581]">{explanation.possible_consequences}</p>
                    </div>
                  )}

                  <div>
                    <h4 className="font-semibold text-[#0a192f] mb-1">Suggested Alternative Drafting</h4>
                    <p className="leading-relaxed text-[#0a192f] p-3 bg-[#f8f9fa] border border-[#e5e7eb] rounded font-mono text-[11px]">
                      {explanation.suggested_improvement}
                    </p>
                  </div>

                  {explanation.relevant_examples && explanation.relevant_examples.length > 0 && (
                    <div>
                      <h4 className="font-semibold text-[#0a192f] mb-1.5">Dataset Clauses</h4>
                      <div className="space-y-2">
                        {explanation.relevant_examples.map((ex) => (
                          <div key={ex.id} className="p-2.5 bg-[#f8f9fa] border border-[#e5e7eb] rounded text-[11px]">
                            <div className="flex items-center justify-between mb-1">
                              <span className="font-semibold text-[#102a43]">{ex.category}</span>
                              {ex.similarity_score != null && (
                                <span className="text-[10px] text-[#627d98]">
                                  Similarity: {(ex.similarity_score * 100).toFixed(1)}%
                                </span>
                              )}
                            </div>
                            <p className="text-[#486581] line-clamp-3">{ex.clause_text}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {explanation.important_limitation && (
                    <div className="text-[10px] text-[#829ab1] pt-2 border-t border-[#f1f3f5] italic">
                      {explanation.important_limitation}
                    </div>
                  )}
                </div>
              ) : null}
            </div>

            <div className="p-4 border-t border-[#e5e7eb] flex justify-end bg-[#fcfcfb]">
              <button
                onClick={() => setSelectedRisk(null)}
                className="px-4 py-1.5 border border-[#cbd5e1] rounded text-xs font-medium text-[#486581] hover:bg-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
