"use client";

import { useState, useEffect } from "react";
import { 
  ShieldExclamationIcon,
  EyeIcon,
  DocumentTextIcon,
  CameraIcon,
  ChartBarIcon,
  UserIcon,
  CalendarIcon,
  CurrencyDollarIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  XCircleIcon,
  ClockIcon
} from "@heroicons/react/24/outline";
import { FraudCase } from "@/types";

interface FraudCaseManagementProps {
  cases: FraudCase[];
  onCaseUpdate: (caseId: string, updates: Partial<FraudCase>) => void;
  onCaseInvestigate: (fraudCase: FraudCase) => void;
}

export default function FraudCaseManagement({ cases, onCaseUpdate, onCaseInvestigate }: FraudCaseManagementProps) {
  const [selectedStatus, setSelectedStatus] = useState<string>('all');
  const [selectedType, setSelectedType] = useState<string>('all');
  const [filteredCases, setFilteredCases] = useState<FraudCase[]>(cases);
  const [selectedCase, setSelectedCase] = useState<FraudCase | null>(null);
  const [sortBy, setSortBy] = useState<'date' | 'confidence' | 'loss'>('date');

  useEffect(() => {
    let filtered = cases;

    if (selectedStatus !== 'all') {
      filtered = filtered.filter(fraudCase => fraudCase.status === selectedStatus);
    }

    if (selectedType !== 'all') {
      filtered = filtered.filter(fraudCase => fraudCase.type === selectedType);
    }

    // Sort cases
    filtered.sort((a, b) => {
      switch (sortBy) {
        case 'confidence':
          return b.confidence - a.confidence;
        case 'loss':
          return (b.estimatedLoss || 0) - (a.estimatedLoss || 0);
        case 'date':
        default:
          return new Date(b.detectedAt).getTime() - new Date(a.detectedAt).getTime();
      }
    });

    setFilteredCases(filtered);
  }, [cases, selectedStatus, selectedType, sortBy]);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'investigating': return 'bg-yellow-100 text-yellow-800 border-yellow-200';
      case 'confirmed': return 'bg-red-100 text-red-800 border-red-200';
      case 'false_positive': return 'bg-gray-100 text-gray-800 border-gray-200';
      case 'resolved': return 'bg-green-100 text-green-800 border-green-200';
      default: return 'bg-blue-100 text-blue-800 border-blue-200';
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'tampering': return ShieldExclamationIcon;
      case 'bypass': return ExclamationTriangleIcon;
      case 'consumption_anomaly': return ChartBarIcon;
      case 'reverse_flow': return DocumentTextIcon;
      default: return ShieldExclamationIcon;
    }
  };

  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.9) return 'text-red-600';
    if (confidence >= 0.7) return 'text-orange-600';
    if (confidence >= 0.5) return 'text-yellow-600';
    return 'text-blue-600';
  };

  const handleStatusUpdate = (caseId: string, newStatus: string) => {
    onCaseUpdate(caseId, { status: newStatus as any });
  };

  const getTimeAgo = (timestamp: Date) => {
    const now = new Date();
    const diff = now.getTime() - new Date(timestamp).getTime();
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    const hours = Math.floor(diff / (1000 * 60 * 60));
    const minutes = Math.floor(diff / (1000 * 60));

    if (days > 0) return `${days}d ago`;
    if (hours > 0) return `${hours}h ago`;
    if (minutes > 0) return `${minutes}m ago`;
    return 'Just now';
  };

  return (
    <div className="space-y-6">
      {/* Case Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <ShieldExclamationIcon className="h-8 w-8 text-red-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                {cases.filter(c => c.status === 'investigating').length}
              </div>
              <div className="text-sm text-gray-600">Under Investigation</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <CheckCircleIcon className="h-8 w-8 text-green-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                {cases.filter(c => c.status === 'confirmed').length}
              </div>
              <div className="text-sm text-gray-600">Confirmed Cases</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <CurrencyDollarIcon className="h-8 w-8 text-orange-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                ${cases.reduce((sum, c) => sum + (c.estimatedLoss || 0), 0).toLocaleString()}
              </div>
              <div className="text-sm text-gray-600">Estimated Loss</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <CurrencyDollarIcon className="h-8 w-8 text-blue-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                ${cases.reduce((sum, c) => sum + (c.recoveredAmount || 0), 0).toLocaleString()}
              </div>
              <div className="text-sm text-gray-600">Recovered Amount</div>
            </div>
          </div>
        </div>
      </div>

      {/* Filters and Controls */}
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <div className="flex flex-wrap items-center gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Status</label>
            <select
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
            >
              <option value="all">All Statuses</option>
              <option value="investigating">Investigating</option>
              <option value="confirmed">Confirmed</option>
              <option value="false_positive">False Positive</option>
              <option value="resolved">Resolved</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Type</label>
            <select
              value={selectedType}
              onChange={(e) => setSelectedType(e.target.value)}
              className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
            >
              <option value="all">All Types</option>
              <option value="tampering">Tampering</option>
              <option value="bypass">Bypass</option>
              <option value="consumption_anomaly">Consumption Anomaly</option>
              <option value="reverse_flow">Reverse Flow</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Sort By</label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as any)}
              className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
            >
              <option value="date">Detection Date</option>
              <option value="confidence">Confidence Score</option>
              <option value="loss">Estimated Loss</option>
            </select>
          </div>

          <div className="flex-1"></div>

          <div className="text-sm text-gray-600">
            Showing {filteredCases.length} of {cases.length} cases
          </div>
        </div>
      </div>

      {/* Case List */}
      <div className="bg-white rounded-lg border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900">Fraud Cases</h3>
        </div>

        <div className="divide-y divide-gray-200">
          {filteredCases.length === 0 ? (
            <div className="px-6 py-8 text-center text-gray-500">
              No fraud cases match the selected filters.
            </div>
          ) : (
            filteredCases.map((fraudCase) => {
              const TypeIcon = getTypeIcon(fraudCase.type);
              
              return (
                <div key={fraudCase.id} className="px-6 py-4 hover:bg-gray-50">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start space-x-3">
                      <div className="flex-shrink-0 p-2 bg-red-100 rounded-full">
                        <TypeIcon className="h-5 w-5 text-red-600" />
                      </div>

                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2 mb-1">
                          <h4 className="text-sm font-medium text-gray-900">
                            Case #{fraudCase.id.slice(-8).toUpperCase()}
                          </h4>
                          <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${getStatusColor(fraudCase.status)}`}>
                            {fraudCase.status.replace('_', ' ').toUpperCase()}
                          </span>
                          <span className={`text-sm font-medium ${getConfidenceColor(fraudCase.confidence)}`}>
                            {(fraudCase.confidence * 100).toFixed(1)}% confidence
                          </span>
                        </div>

                        <div className="flex items-center space-x-4 text-sm text-gray-600 mb-2">
                          <span className="capitalize">{fraudCase.type.replace('_', ' ')}</span>
                          <span>•</span>
                          <span>Meter: {fraudCase.meterId}</span>
                          <span>•</span>
                          <span>Customer: {fraudCase.customerId}</span>
                        </div>

                        <div className="flex items-center space-x-4 text-xs text-gray-500">
                          <div className="flex items-center">
                            <CalendarIcon className="h-4 w-4 mr-1" />
                            Detected {getTimeAgo(fraudCase.detectedAt)}
                          </div>
                          
                          {fraudCase.estimatedLoss && (
                            <div className="flex items-center">
                              <CurrencyDollarIcon className="h-4 w-4 mr-1" />
                              Est. Loss: ${fraudCase.estimatedLoss.toLocaleString()}
                            </div>
                          )}
                          
                          {fraudCase.investigator && (
                            <div className="flex items-center">
                              <UserIcon className="h-4 w-4 mr-1" />
                              {fraudCase.investigator}
                            </div>
                          )}

                          <div className="flex items-center">
                            <ChartBarIcon className="h-4 w-4 mr-1" />
                            Anomaly Score: {fraudCase.evidence.anomalyScore.toFixed(2)}
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center space-x-2 ml-4">
                      {fraudCase.status === 'investigating' && (
                        <>
                          <button
                            onClick={() => handleStatusUpdate(fraudCase.id, 'confirmed')}
                            className="inline-flex items-center px-2.5 py-1.5 border border-red-300 shadow-sm text-xs font-medium rounded text-red-700 bg-white hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
                          >
                            <CheckCircleIcon className="h-3 w-3 mr-1" />
                            Confirm Fraud
                          </button>
                          <button
                            onClick={() => handleStatusUpdate(fraudCase.id, 'false_positive')}
                            className="inline-flex items-center px-2.5 py-1.5 border border-gray-300 shadow-sm text-xs font-medium rounded text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500"
                          >
                            <XCircleIcon className="h-3 w-3 mr-1" />
                            False Positive
                          </button>
                        </>
                      )}

                      {fraudCase.status === 'confirmed' && (
                        <button
                          onClick={() => handleStatusUpdate(fraudCase.id, 'resolved')}
                          className="inline-flex items-center px-2.5 py-1.5 border border-green-300 shadow-sm text-xs font-medium rounded text-green-700 bg-white hover:bg-green-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500"
                        >
                          <CheckCircleIcon className="h-3 w-3 mr-1" />
                          Mark Resolved
                        </button>
                      )}

                      <button
                        onClick={() => onCaseInvestigate(fraudCase)}
                        className="inline-flex items-center px-2.5 py-1.5 border border-blue-300 shadow-sm text-xs font-medium rounded text-blue-700 bg-white hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                      >
                        <EyeIcon className="h-3 w-3 mr-1" />
                        Investigate
                      </button>
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}