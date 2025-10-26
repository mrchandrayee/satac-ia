"use client";

import { useState } from "react";
import { 
  ChartBarIcon,
  DocumentTextIcon,
  CameraIcon,
  MapPinIcon,
  ClockIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon,
  ArrowTrendingUpIcon,
  ArrowTrendingDownIcon
} from "@heroicons/react/24/outline";
import { FraudCase } from "@/types";

interface EvidencePresentationProps {
  fraudCase: FraudCase;
  onClose: () => void;
  onUpdateCase: (updates: Partial<FraudCase>) => void;
  onAnalyzeMeter?: (meterId: string, startTime: string, endTime: string) => Promise<void>;
  analyzing?: boolean;
}

interface ConsumptionDataPoint {
  timestamp: string;
  consumption: number;
  expected: number;
  anomaly: boolean;
}

export default function EvidencePresentation({ fraudCase, onClose, onUpdateCase, onAnalyzeMeter, analyzing }: EvidencePresentationProps) {
  const [activeTab, setActiveTab] = useState<'overview' | 'patterns' | 'timeline' | 'documentation'>('overview');
  const [notes, setNotes] = useState(fraudCase.notes || '');

  // Mock consumption data for visualization
  const consumptionData: ConsumptionDataPoint[] = Array.from({ length: 30 }, (_, i) => {
    const date = new Date();
    date.setDate(date.getDate() - (29 - i));
    const baseConsumption = 150 + Math.sin(i * 0.2) * 30;
    const anomaly = i > 15 && i < 25; // Anomaly period
    const consumption = anomaly ? baseConsumption * 0.3 : baseConsumption + (Math.random() - 0.5) * 20;
    
    return {
      timestamp: date.toISOString().split('T')[0],
      consumption: Math.max(0, consumption),
      expected: baseConsumption,
      anomaly
    };
  });

  const handleSaveNotes = () => {
    onUpdateCase({ notes });
  };

  const getAnomalyDescription = (type: string) => {
    switch (type) {
      case 'tampering':
        return 'Physical tampering detected through sensor anomalies and consumption pattern changes.';
      case 'bypass':
        return 'Electrical bypass detected through current flow analysis and power factor irregularities.';
      case 'consumption_anomaly':
        return 'Unusual consumption patterns detected through AI analysis of historical data.';
      case 'reverse_flow':
        return 'Reverse power flow detected indicating potential energy theft or meter manipulation.';
      default:
        return 'Fraudulent activity detected through automated analysis systems.';
    }
  };

  const renderConsumptionChart = () => {
    const maxConsumption = Math.max(...consumptionData.map(d => Math.max(d.consumption, d.expected)));
    
    return (
      <div className="bg-white p-4 rounded-lg border border-gray-200">
        <h4 className="font-medium text-gray-900 mb-4">Consumption Pattern Analysis</h4>
        <div className="relative h-64">
          <svg className="w-full h-full" viewBox="0 0 800 200">
            {/* Grid lines */}
            {[0, 1, 2, 3, 4].map(i => (
              <line
                key={i}
                x1="0"
                y1={i * 40}
                x2="800"
                y2={i * 40}
                stroke="#f3f4f6"
                strokeWidth="1"
              />
            ))}
            
            {/* Expected consumption line */}
            <polyline
              fill="none"
              stroke="#10b981"
              strokeWidth="2"
              strokeDasharray="5,5"
              points={consumptionData.map((d, i) => 
                `${(i / (consumptionData.length - 1)) * 800},${200 - (d.expected / maxConsumption) * 180}`
              ).join(' ')}
            />
            
            {/* Actual consumption line */}
            <polyline
              fill="none"
              stroke="#3b82f6"
              strokeWidth="2"
              points={consumptionData.map((d, i) => 
                `${(i / (consumptionData.length - 1)) * 800},${200 - (d.consumption / maxConsumption) * 180}`
              ).join(' ')}
            />
            
            {/* Anomaly markers */}
            {consumptionData.map((d, i) => 
              d.anomaly ? (
                <circle
                  key={i}
                  cx={(i / (consumptionData.length - 1)) * 800}
                  cy={200 - (d.consumption / maxConsumption) * 180}
                  r="4"
                  fill="#ef4444"
                  stroke="#ffffff"
                  strokeWidth="2"
                />
              ) : null
            )}
          </svg>
          
          <div className="absolute bottom-0 left-0 right-0 flex justify-between text-xs text-gray-500 mt-2">
            <span>{consumptionData[0]?.timestamp}</span>
            <span>{consumptionData[Math.floor(consumptionData.length / 2)]?.timestamp}</span>
            <span>{consumptionData[consumptionData.length - 1]?.timestamp}</span>
          </div>
        </div>
        
        <div className="flex items-center justify-center space-x-6 mt-4 text-sm">
          <div className="flex items-center">
            <div className="w-4 h-0.5 bg-blue-500 mr-2"></div>
            <span>Actual Consumption</span>
          </div>
          <div className="flex items-center">
            <div className="w-4 h-0.5 bg-green-500 border-dashed border-t mr-2"></div>
            <span>Expected Consumption</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-red-500 rounded-full mr-2"></div>
            <span>Anomaly Points</span>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50">
      <div className="relative top-4 mx-auto p-5 border w-11/12 max-w-6xl shadow-lg rounded-md bg-white mb-8">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">
              Fraud Case Investigation - #{fraudCase.id.slice(-8).toUpperCase()}
            </h2>
            <p className="text-sm text-gray-600 mt-1">
              {getAnomalyDescription(fraudCase.type)}
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 text-2xl font-bold"
          >
            ×
          </button>
        </div>

        {/* Tab Navigation */}
        <div className="border-b border-gray-200 mb-6">
          <nav className="-mb-px flex space-x-8">
            {[
              { id: 'overview', name: 'Overview', icon: InformationCircleIcon },
              { id: 'patterns', name: 'Pattern Analysis', icon: ChartBarIcon },
              { id: 'timeline', name: 'Timeline', icon: ClockIcon },
              { id: 'documentation', name: 'Documentation', icon: DocumentTextIcon }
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
                <tab.icon className="h-4 w-4 mr-2" />
                {tab.name}
              </button>
            ))}
          </nav>
        </div>

        {/* Tab Content */}
        <div className="space-y-6">
          {activeTab === 'overview' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Case Summary */}
              <div className="bg-gray-50 p-6 rounded-lg">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Case Summary</h3>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Case ID:</span>
                    <span className="text-sm font-mono">{fraudCase.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Type:</span>
                    <span className="text-sm capitalize">{fraudCase.type.replace('_', ' ')}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Confidence:</span>
                    <span className="text-sm font-semibold text-red-600">
                      {(fraudCase.confidence * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Status:</span>
                    <span className="text-sm capitalize">{fraudCase.status.replace('_', ' ')}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Detected:</span>
                    <span className="text-sm">{new Date(fraudCase.detectedAt).toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Meter ID:</span>
                    <span className="text-sm font-mono">{fraudCase.meterId}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-gray-600">Customer ID:</span>
                    <span className="text-sm font-mono">{fraudCase.customerId}</span>
                  </div>
                  {fraudCase.estimatedLoss && (
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Estimated Loss:</span>
                      <span className="text-sm font-semibold text-red-600">
                        ${fraudCase.estimatedLoss.toLocaleString()}
                      </span>
                    </div>
                  )}
                  {fraudCase.recoveredAmount && (
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Recovered:</span>
                      <span className="text-sm font-semibold text-green-600">
                        ${fraudCase.recoveredAmount.toLocaleString()}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Evidence Summary */}
              <div className="bg-gray-50 p-6 rounded-lg">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Evidence Summary</h3>
                <div className="space-y-4">
                  <div>
                    <div className="flex items-center mb-2">
                      <ExclamationTriangleIcon className="h-5 w-5 text-red-500 mr-2" />
                      <span className="font-medium text-gray-900">Anomaly Score</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2">
                      <div 
                        className="bg-red-500 h-2 rounded-full" 
                        style={{ width: `${fraudCase.evidence.anomalyScore * 100}%` }}
                      ></div>
                    </div>
                    <span className="text-sm text-gray-600">
                      {(fraudCase.evidence.anomalyScore * 100).toFixed(1)}% anomaly detected
                    </span>
                  </div>

                  <div>
                    <div className="flex items-center mb-2">
                      <ChartBarIcon className="h-5 w-5 text-blue-500 mr-2" />
                      <span className="font-medium text-gray-900">Detected Patterns</span>
                    </div>
                    <div className="space-y-1">
                      {fraudCase.evidence.patterns.map((pattern, index) => (
                        <div key={index} className="text-sm text-gray-600 bg-white px-3 py-1 rounded">
                          {pattern}
                        </div>
                      ))}
                    </div>
                  </div>

                  {fraudCase.evidence.images && fraudCase.evidence.images.length > 0 && (
                    <div>
                      <div className="flex items-center mb-2">
                        <CameraIcon className="h-5 w-5 text-green-500 mr-2" />
                        <span className="font-medium text-gray-900">Visual Evidence</span>
                      </div>
                      <div className="text-sm text-gray-600">
                        {fraudCase.evidence.images.length} image(s) available
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {activeTab === 'patterns' && (
            <div className="space-y-6">
              {renderConsumptionChart()}
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="bg-white p-4 rounded-lg border border-gray-200">
                  <h4 className="font-medium text-gray-900 mb-4">Statistical Analysis</h4>
                  <div className="space-y-3">
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Average Daily Consumption:</span>
                      <span className="text-sm font-medium">
                        {(consumptionData.reduce((sum, d) => sum + d.consumption, 0) / consumptionData.length).toFixed(1)} kWh
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Expected Average:</span>
                      <span className="text-sm font-medium">
                        {(consumptionData.reduce((sum, d) => sum + d.expected, 0) / consumptionData.length).toFixed(1)} kWh
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Deviation:</span>
                      <span className="text-sm font-medium text-red-600">
                        -45.2% below expected
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Anomaly Period:</span>
                      <span className="text-sm font-medium">
                        {consumptionData.filter(d => d.anomaly).length} days
                      </span>
                    </div>
                  </div>
                </div>

                <div className="bg-white p-4 rounded-lg border border-gray-200">
                  <h4 className="font-medium text-gray-900 mb-4">Pattern Indicators</h4>
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-gray-600">Sudden Drop Detection:</span>
                      <div className="flex items-center">
                        <ArrowTrendingDownIcon className="h-4 w-4 text-red-500 mr-1" />
                        <span className="text-sm font-medium text-red-600">Detected</span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-gray-600">Consistent Low Usage:</span>
                      <div className="flex items-center">
                        <ExclamationTriangleIcon className="h-4 w-4 text-orange-500 mr-1" />
                        <span className="text-sm font-medium text-orange-600">High Risk</span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-gray-600">Time Pattern Anomaly:</span>
                      <div className="flex items-center">
                        <ClockIcon className="h-4 w-4 text-yellow-500 mr-1" />
                        <span className="text-sm font-medium text-yellow-600">Moderate</span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-gray-600">Neighbor Comparison:</span>
                      <div className="flex items-center">
                        <ArrowTrendingDownIcon className="h-4 w-4 text-red-500 mr-1" />
                        <span className="text-sm font-medium text-red-600">Outlier</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'timeline' && (
            <div className="bg-white p-6 rounded-lg border border-gray-200">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Investigation Timeline</h3>
              <div className="space-y-4">
                <div className="flex items-start">
                  <div className="flex-shrink-0 w-2 h-2 bg-red-500 rounded-full mt-2 mr-4"></div>
                  <div>
                    <div className="text-sm font-medium text-gray-900">
                      Fraud Detected by AI System
                    </div>
                    <div className="text-xs text-gray-500">
                      {new Date(fraudCase.detectedAt).toLocaleString()}
                    </div>
                    <div className="text-sm text-gray-600 mt-1">
                      Anomaly detection algorithm flagged unusual consumption pattern with {(fraudCase.confidence * 100).toFixed(1)}% confidence.
                    </div>
                  </div>
                </div>

                <div className="flex items-start">
                  <div className="flex-shrink-0 w-2 h-2 bg-yellow-500 rounded-full mt-2 mr-4"></div>
                  <div>
                    <div className="text-sm font-medium text-gray-900">
                      Case Assigned for Investigation
                    </div>
                    <div className="text-xs text-gray-500">
                      {new Date(fraudCase.detectedAt.getTime() + 3600000).toLocaleString()}
                    </div>
                    <div className="text-sm text-gray-600 mt-1">
                      Case automatically assigned to fraud investigation team for manual review.
                    </div>
                  </div>
                </div>

                {fraudCase.investigator && (
                  <div className="flex items-start">
                    <div className="flex-shrink-0 w-2 h-2 bg-blue-500 rounded-full mt-2 mr-4"></div>
                    <div>
                      <div className="text-sm font-medium text-gray-900">
                        Investigator Assigned
                      </div>
                      <div className="text-xs text-gray-500">
                        {new Date(fraudCase.detectedAt.getTime() + 7200000).toLocaleString()}
                      </div>
                      <div className="text-sm text-gray-600 mt-1">
                        Case assigned to {fraudCase.investigator} for detailed investigation.
                      </div>
                    </div>
                  </div>
                )}

                <div className="flex items-start">
                  <div className="flex-shrink-0 w-2 h-2 bg-gray-300 rounded-full mt-2 mr-4"></div>
                  <div>
                    <div className="text-sm font-medium text-gray-900">
                      Evidence Collection in Progress
                    </div>
                    <div className="text-xs text-gray-500">
                      Current Status
                    </div>
                    <div className="text-sm text-gray-600 mt-1">
                      Gathering additional evidence and preparing for field investigation.
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'documentation' && (
            <div className="space-y-6">
              <div className="bg-white p-6 rounded-lg border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Investigation Notes</h3>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Add investigation notes, observations, and next steps..."
                  className="w-full h-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
                />
                <div className="flex justify-end mt-3">
                  <button
                    onClick={handleSaveNotes}
                    className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    Save Notes
                  </button>
                </div>
              </div>

              <div className="bg-white p-6 rounded-lg border border-gray-200">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Evidence Files</h3>
                <div className="space-y-3">
                  <div className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                    <div className="flex items-center">
                      <DocumentTextIcon className="h-5 w-5 text-blue-500 mr-3" />
                      <div>
                        <div className="text-sm font-medium text-gray-900">Consumption Analysis Report</div>
                        <div className="text-xs text-gray-500">Generated automatically</div>
                      </div>
                    </div>
                    <button className="text-blue-600 hover:text-blue-800 text-sm font-medium">
                      Download
                    </button>
                  </div>

                  <div className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                    <div className="flex items-center">
                      <ChartBarIcon className="h-5 w-5 text-green-500 mr-3" />
                      <div>
                        <div className="text-sm font-medium text-gray-900">Pattern Analysis Charts</div>
                        <div className="text-xs text-gray-500">AI-generated visualizations</div>
                      </div>
                    </div>
                    <button className="text-blue-600 hover:text-blue-800 text-sm font-medium">
                      View
                    </button>
                  </div>

                  {fraudCase.evidence.images && fraudCase.evidence.images.length > 0 && (
                    <div className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                      <div className="flex items-center">
                        <CameraIcon className="h-5 w-5 text-purple-500 mr-3" />
                        <div>
                          <div className="text-sm font-medium text-gray-900">Field Investigation Photos</div>
                          <div className="text-xs text-gray-500">{fraudCase.evidence.images.length} images</div>
                        </div>
                      </div>
                      <button className="text-blue-600 hover:text-blue-800 text-sm font-medium">
                        View Gallery
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end space-x-3 pt-6 border-t border-gray-200 mt-6">
          <button
            onClick={onClose}
            className="px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            Close
          </button>
          
          {fraudCase.status === 'investigating' && (
            <>
              <button
                onClick={() => {
                  onUpdateCase({ status: 'false_positive' });
                  onClose();
                }}
                className="px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500"
              >
                Mark as False Positive
              </button>
              <button
                onClick={() => {
                  onUpdateCase({ status: 'confirmed' });
                  onClose();
                }}
                className="px-4 py-2 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-red-600 hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
              >
                Confirm Fraud
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}