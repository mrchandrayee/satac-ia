"use client";

import { useEffect, useState } from "react";
import { apiClient } from "@/lib/api";
import FraudCaseManagement from "@/components/fraud/FraudCaseManagement";
import EvidencePresentation from "@/components/fraud/EvidencePresentation";
import FraudPatternAnalysis from "@/components/fraud/FraudPatternAnalysis";
import { FraudCase } from "@/types";

export default function FraudDetectionPage() {
  const [fraudCases, setFraudCases] = useState<FraudCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'cases' | 'patterns' | 'investigation'>('cases');
  const [selectedCase, setSelectedCase] = useState<FraudCase | null>(null);

  useEffect(() => {
    loadFraudData();
  }, []);

  const loadFraudData = async () => {
    try {
      const response = await apiClient.getFraudCases();
      
      if (response.data) {
        const cases = Array.isArray(response.data) ? response.data : (response.data as any).items || [];
        setFraudCases(cases);
      }
    } catch (error) {
      console.error('Failed to load fraud data:', error);
      
      // Generate mock fraud cases for demonstration
      const mockCases: FraudCase[] = Array.from({ length: 25 }, (_, i) => ({
        id: `fraud-case-${i + 1}`,
        meterId: `meter-${i + 1}`,
        customerId: `customer-${i + 1}`,
        type: ['tampering', 'bypass', 'consumption_anomaly', 'reverse_flow'][Math.floor(Math.random() * 4)] as any,
        confidence: 0.5 + Math.random() * 0.5, // 50-100% confidence
        detectedAt: new Date(Date.now() - Math.random() * 30 * 24 * 60 * 60 * 1000), // Last 30 days
        status: ['investigating', 'confirmed', 'false_positive', 'resolved'][Math.floor(Math.random() * 4)] as any,
        evidence: {
          anomalyScore: Math.random(),
          patterns: [
            'Sudden consumption drop detected',
            'Consistent low usage pattern',
            'Power factor irregularities',
            'Voltage anomalies detected'
          ].slice(0, Math.floor(Math.random() * 3) + 1),
          historicalData: [],
          images: Math.random() > 0.7 ? ['image1.jpg', 'image2.jpg'] : undefined
        },
        investigator: Math.random() > 0.5 ? `Investigator ${Math.floor(i / 5) + 1}` : undefined,
        estimatedLoss: Math.random() > 0.3 ? Math.floor(Math.random() * 10000) + 1000 : undefined,
        recoveredAmount: Math.random() > 0.7 ? Math.floor(Math.random() * 5000) + 500 : undefined,
        notes: Math.random() > 0.6 ? `Investigation notes for case ${i + 1}. Preliminary findings suggest potential fraud activity.` : undefined
      }));

      setFraudCases(mockCases);
    } finally {
      setLoading(false);
    }
  };

  const handleCaseUpdate = async (caseId: string, updates: Partial<FraudCase>) => {
    try {
      // In a real implementation, this would call the API
      // await apiClient.updateFraudCase(caseId, updates);
      
      // Update local state
      setFraudCases(prevCases => 
        prevCases.map(fraudCase => 
          fraudCase.id === caseId 
            ? { ...fraudCase, ...updates }
            : fraudCase
        )
      );

      // If we're updating the selected case, update it too
      if (selectedCase && selectedCase.id === caseId) {
        setSelectedCase(prev => prev ? { ...prev, ...updates } : null);
      }
    } catch (error) {
      console.error('Failed to update fraud case:', error);
      
      // Update local state anyway for demo purposes
      setFraudCases(prevCases => 
        prevCases.map(fraudCase => 
          fraudCase.id === caseId 
            ? { ...fraudCase, ...updates }
            : fraudCase
        )
      );
    }
  };

  const handleCaseInvestigate = (fraudCase: FraudCase) => {
    setSelectedCase(fraudCase);
    setActiveTab('investigation');
  };

  const handleCloseInvestigation = () => {
    setSelectedCase(null);
    setActiveTab('cases');
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="loading-spinner"></div>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Fraud Detection</h1>
        <p className="text-gray-600">AI-powered fraud case management and investigation tools</p>
      </div>

      {/* Tab Navigation */}
      <div className="mb-6">
        <nav className="flex space-x-8" aria-label="Tabs">
          {[
            { id: 'cases', name: 'Case Management', count: fraudCases.filter(c => c.status === 'investigating').length },
            { id: 'patterns', name: 'Pattern Analysis', count: new Set(fraudCases.map(c => c.type)).size },
            { id: 'investigation', name: 'Investigation Tools', count: selectedCase ? 1 : 0 }
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              } whitespace-nowrap py-2 px-1 border-b-2 font-medium text-sm flex items-center`}
            >
              {tab.name}
              {tab.count > 0 && (
                <span className={`ml-2 py-0.5 px-2 rounded-full text-xs ${
                  activeTab === tab.id
                    ? 'bg-blue-100 text-blue-600'
                    : 'bg-gray-100 text-gray-900'
                }`}>
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      {activeTab === 'cases' && (
        <FraudCaseManagement
          cases={fraudCases}
          onCaseUpdate={handleCaseUpdate}
          onCaseInvestigate={handleCaseInvestigate}
        />
      )}

      {activeTab === 'patterns' && (
        <FraudPatternAnalysis cases={fraudCases} />
      )}

      {activeTab === 'investigation' && selectedCase && (
        <EvidencePresentation
          fraudCase={selectedCase}
          onClose={handleCloseInvestigation}
          onUpdateCase={(updates) => handleCaseUpdate(selectedCase.id, updates)}
        />
      )}

      {activeTab === 'investigation' && !selectedCase && (
        <div className="bg-white rounded-lg border border-gray-200 p-8 text-center">
          <div className="text-gray-500">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <h3 className="mt-2 text-sm font-medium text-gray-900">No case selected</h3>
            <p className="mt-1 text-sm text-gray-500">
              Select a fraud case from the Case Management tab to begin investigation.
            </p>
            <div className="mt-6">
              <button
                onClick={() => setActiveTab('cases')}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                View Cases
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}