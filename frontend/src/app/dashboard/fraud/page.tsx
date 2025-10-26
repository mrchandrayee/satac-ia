"use client";

import { useEffect, useState } from "react";
import { apiClient } from "@/lib/api";
import FraudCaseManagement from "@/components/fraud/FraudCaseManagement";
import EvidencePresentation from "@/components/fraud/EvidencePresentation";
import FraudPatternAnalysis from "@/components/fraud/FraudPatternAnalysis";
import { FraudCase, FraudDetectionSystemStatus, FraudDetectionStatistics } from "@/types";

export default function FraudDetectionPage() {
  const [fraudCases, setFraudCases] = useState<FraudCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'cases' | 'patterns' | 'investigation' | 'system'>('cases');
  const [selectedCase, setSelectedCase] = useState<FraudCase | null>(null);
  const [systemStatus, setSystemStatus] = useState<FraudDetectionSystemStatus | null>(null);
  const [statistics, setStatistics] = useState<FraudDetectionStatistics | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzingMeterId, setAnalyzingMeterId] = useState('');
  const [analysisTimeRange, setAnalysisTimeRange] = useState(24);

  useEffect(() => {
    loadFraudData();
    loadSystemStatus();
    loadStatistics();
  }, []);

  const loadFraudData = async () => {
    try {
      // For now, keep mock data until we have a proper case management API
      // In the future, this could be replaced with actual case data from the backend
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
    } catch (error) {
      console.error('Failed to load fraud data:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadSystemStatus = async () => {
    try {
      const response = await apiClient.getFraudDetectionSystemStatus();
      if (response.data) {
        setSystemStatus(response.data as FraudDetectionSystemStatus);
      }
    } catch (error) {
      console.error('Failed to load system status:', error);
    }
  };

  const loadStatistics = async () => {
    try {
      const response = await apiClient.getFraudDetectionStatistics();
      if (response.data) {
        setStatistics(response.data as FraudDetectionStatistics);
      }
    } catch (error) {
      console.error('Failed to load statistics:', error);
    }
  };

  const handleAnalyzeMeter = async (meterId: string, startTime: string, endTime: string) => {
    setAnalyzing(true);
    try {
      const response = await apiClient.analyzeFraud({
        meter_id: meterId,
        start_time: startTime,
        end_time: endTime,
        include_baseline: true
      });

      if (response.data) {
        // Handle analysis result - could add to cases or show in UI
        console.log('Analysis result:', response.data);
        // You could create a new "case" from this analysis result
      }
    } catch (error) {
      console.error('Failed to analyze meter:', error);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleBatchAnalyze = async (meterIds: string[], timeRangeHours: number) => {
    setAnalyzing(true);
    try {
      const response = await apiClient.batchAnalyzeFraud({
        meter_ids: meterIds,
        time_range_hours: timeRangeHours,
        async_processing: false
      });

      if (response.data) {
        console.log('Batch analysis result:', response.data);
        // Handle batch results
      }
    } catch (error) {
      console.error('Failed to batch analyze:', error);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleCaseUpdate = async (caseId: string, updates: Partial<FraudCase>) => {
    try {
      // In a real implementation, this would call the API
      // await apiClient.updateFraudCase(caseId, updates);
      
      // Update local state
      setFraudCases((prevCases: FraudCase[]) => 
        prevCases.map((fraudCase: FraudCase) => 
          fraudCase.id === caseId 
            ? { ...fraudCase, ...updates }
            : fraudCase
        )
      );

      // If we're updating the selected case, update it too
      if (selectedCase && selectedCase.id === caseId) {
        setSelectedCase((prev: FraudCase | null) => prev ? { ...prev, ...updates } : null);
      }
    } catch (error) {
      console.error('Failed to update fraud case:', error);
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

  const handleManualAnalysis = async () => {
    if (!analyzingMeterId) return;
    
    const endTime = new Date().toISOString();
    const startTime = new Date(Date.now() - analysisTimeRange * 60 * 60 * 1000).toISOString();
    
    await handleAnalyzeMeter(analyzingMeterId, startTime, endTime);
  };

  const handleGenerateBaseline = async () => {
    if (!analyzingMeterId) return;
    
    setAnalyzing(true);
    try {
      const response = await apiClient.generateBaseline({
        meter_id: analyzingMeterId,
        days_lookback: 30,
        force_regenerate: false
      });

      if (response.data) {
        console.log('Baseline generated:', response.data);
        alert('Baseline generated successfully!');
      }
    } catch (error) {
      console.error('Failed to generate baseline:', error);
      alert('Failed to generate baseline');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleRetrainModels = async () => {
    setAnalyzing(true);
    try {
      const response = await apiClient.retrainFraudDetectionModels();
      if (response.data) {
        console.log('Models retrained:', response.data);
        alert('Models retrained successfully!');
        // Refresh system status
        loadSystemStatus();
      }
    } catch (error) {
      console.error('Failed to retrain models:', error);
      alert('Failed to retrain models');
    } finally {
      setAnalyzing(false);
    }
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

      {/* System Status Overview */}
      {systemStatus && (
        <div className="mb-6 bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-semibold text-gray-900">System Status</h3>
              <div className="flex items-center space-x-4 mt-2">
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                  systemStatus.system_initialized 
                    ? 'bg-green-100 text-green-800' 
                    : 'bg-red-100 text-red-800'
                }`}>
                  {systemStatus.system_initialized ? 'Operational' : 'Initializing'}
                </span>
                {systemStatus.last_training_time && (
                  <span className="text-sm text-gray-600">
                    Last trained: {new Date(systemStatus.last_training_time).toLocaleDateString()}
                  </span>
                )}
              </div>
            </div>
            <button
              onClick={() => {
                loadSystemStatus();
                loadStatistics();
              }}
              className="inline-flex items-center px-4 py-2 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Refresh Status
            </button>
          </div>
        </div>
      )}

      {/* Tab Navigation */}
      <div className="mb-6">
        <nav className="flex space-x-8" aria-label="Tabs">
          {[
            { id: 'cases', name: 'Case Management', count: fraudCases.filter(c => c.status === 'investigating').length },
            { id: 'patterns', name: 'Pattern Analysis', count: new Set(fraudCases.map(c => c.type)).size },
            { id: 'investigation', name: 'Investigation Tools', count: selectedCase ? 1 : 0 },
            { id: 'system', name: 'System Management', count: 0 }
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
        <FraudPatternAnalysis 
          cases={fraudCases} 
        />
      )}

      {activeTab === 'investigation' && selectedCase && (
        <EvidencePresentation
          fraudCase={selectedCase}
          onClose={handleCloseInvestigation}
          onUpdateCase={(updates) => handleCaseUpdate(selectedCase.id, updates)}
        />
      )}

      {activeTab === 'system' && (
        <div className="space-y-6">
          {/* Manual Analysis */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Manual Fraud Analysis</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Meter ID</label>
                <input
                  type="text"
                  placeholder="Enter meter ID"
                  className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
                  onChange={(e) => setAnalyzingMeterId(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Time Range (hours)</label>
                <select
                  value={analysisTimeRange}
                  onChange={(e) => setAnalysisTimeRange(Number(e.target.value))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
                >
                  <option value={24}>24 hours</option>
                  <option value={72}>3 days</option>
                  <option value={168}>1 week</option>
                  <option value={720}>30 days</option>
                </select>
              </div>
            </div>
            <div className="mt-4 flex space-x-2">
              <button
                onClick={handleManualAnalysis}
                disabled={analyzing || !analyzingMeterId}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
              >
                {analyzing ? 'Analyzing...' : 'Analyze Meter'}
              </button>
              <button
                onClick={handleGenerateBaseline}
                disabled={analyzing || !analyzingMeterId}
                className="inline-flex items-center px-4 py-2 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
              >
                Generate Baseline
              </button>
            </div>
          </div>

          {/* System Configuration */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">System Configuration</h3>
            {systemStatus?.configuration && (
              <div className="grid grid-cols-2 gap-4">
                {Object.entries(systemStatus.configuration).map(([key, value]) => (
                  <div key={key} className="flex justify-between">
                    <span className="text-sm font-medium text-gray-700">{key}:</span>
                    <span className="text-sm text-gray-900">{String(value)}</span>
                  </div>
                ))}
              </div>
            )}
            <div className="mt-4 flex space-x-2">
              <button
                onClick={handleRetrainModels}
                disabled={analyzing}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 disabled:opacity-50"
              >
                Retrain Models
              </button>
            </div>
          </div>

          {/* Statistics */}
          {statistics && (
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Detection Statistics ({statistics.time_range})</h3>
              <div className="grid grid-cols-3 gap-4">
                <div className="text-center">
                  <div className="text-2xl font-bold text-blue-600">{statistics.total_analyses}</div>
                  <div className="text-sm text-gray-600">Total Analyses</div>
                </div>
                <div className="text-center">
                  <div className="text-2xl font-bold text-red-600">{statistics.fraud_cases_detected}</div>
                  <div className="text-sm text-gray-600">Fraud Cases Detected</div>
                </div>
                <div className="text-center">
                  <div className="text-2xl font-bold text-green-600">{statistics.accuracy_rate?.toFixed(1)}%</div>
                  <div className="text-sm text-gray-600">Accuracy Rate</div>
                </div>
              </div>
            </div>
          )}
        </div>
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