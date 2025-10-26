"use client";

import { useState, useEffect } from "react";
import { 
  ChartBarIcon,
  MapPinIcon,
  ClockIcon,
  ArrowTrendingUpIcon,
  ArrowTrendingDownIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon
} from "@heroicons/react/24/outline";
import { FraudCase } from "@/types";

interface FraudPattern {
  id: string;
  type: string;
  description: string;
  frequency: number;
  locations: string[];
  timePattern: string;
  riskLevel: 'low' | 'medium' | 'high' | 'critical';
  trend: 'increasing' | 'decreasing' | 'stable';
  relatedCases: string[];
}

interface FraudPatternAnalysisProps {
  cases: FraudCase[];
  onAnalyzeMeters?: (meterIds: string[], timeRangeHours: number) => Promise<void>;
  analyzing?: boolean;
}

export default function FraudPatternAnalysis({ cases, onAnalyzeMeters, analyzing }: FraudPatternAnalysisProps) {
  const [patterns, setPatterns] = useState<FraudPattern[]>([]);
  const [selectedTimeRange, setSelectedTimeRange] = useState<'7d' | '30d' | '90d' | '1y'>('30d');
  const [selectedPattern, setSelectedPattern] = useState<FraudPattern | null>(null);

  useEffect(() => {
    // Analyze fraud patterns from cases
    const analyzedPatterns: FraudPattern[] = [
      {
        id: 'pattern-1',
        type: 'consumption_anomaly',
        description: 'Sudden consumption drop followed by consistent low usage',
        frequency: cases.filter(c => c.type === 'consumption_anomaly').length,
        locations: ['Zone A', 'Zone C', 'Zone D'],
        timePattern: 'Typically occurs during evening hours (18:00-22:00)',
        riskLevel: 'high',
        trend: 'increasing',
        relatedCases: cases.filter(c => c.type === 'consumption_anomaly').map(c => c.id).slice(0, 5)
      },
      {
        id: 'pattern-2',
        type: 'tampering',
        description: 'Physical meter tampering with sensor disconnection',
        frequency: cases.filter(c => c.type === 'tampering').length,
        locations: ['Zone B', 'Zone E'],
        timePattern: 'Weekend installations, detected on Monday mornings',
        riskLevel: 'critical',
        trend: 'stable',
        relatedCases: cases.filter(c => c.type === 'tampering').map(c => c.id).slice(0, 3)
      },
      {
        id: 'pattern-3',
        type: 'bypass',
        description: 'Electrical bypass with power factor manipulation',
        frequency: cases.filter(c => c.type === 'bypass').length,
        locations: ['Zone A', 'Zone F'],
        timePattern: 'Installed during maintenance windows',
        riskLevel: 'high',
        trend: 'decreasing',
        relatedCases: cases.filter(c => c.type === 'bypass').map(c => c.id).slice(0, 4)
      },
      {
        id: 'pattern-4',
        type: 'reverse_flow',
        description: 'Reverse energy flow indicating meter reversal',
        frequency: cases.filter(c => c.type === 'reverse_flow').length,
        locations: ['Zone C', 'Zone D'],
        timePattern: 'Occurs during peak demand hours (12:00-16:00)',
        riskLevel: 'medium',
        trend: 'increasing',
        relatedCases: cases.filter(c => c.type === 'reverse_flow').map(c => c.id).slice(0, 2)
      }
    ];

    setPatterns(analyzedPatterns);
  }, [cases, selectedTimeRange]);

  const getRiskLevelColor = (level: string) => {
    switch (level) {
      case 'critical': return 'bg-red-100 text-red-800 border-red-200';
      case 'high': return 'bg-orange-100 text-orange-800 border-orange-200';
      case 'medium': return 'bg-yellow-100 text-yellow-800 border-yellow-200';
      case 'low': return 'bg-green-100 text-green-800 border-green-200';
      default: return 'bg-gray-100 text-gray-800 border-gray-200';
    }
  };

  const getTrendIcon = (trend: string) => {
    switch (trend) {
      case 'increasing': return ArrowTrendingUpIcon;
      case 'decreasing': return ArrowTrendingDownIcon;
      default: return InformationCircleIcon;
    }
  };

  const getTrendColor = (trend: string) => {
    switch (trend) {
      case 'increasing': return 'text-red-600';
      case 'decreasing': return 'text-green-600';
      default: return 'text-gray-600';
    }
  };

  const getTypeDistribution = () => {
    const distribution = cases.reduce((acc, fraudCase) => {
      acc[fraudCase.type] = (acc[fraudCase.type] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    return Object.entries(distribution).map(([type, count]) => ({
      type: type.replace('_', ' '),
      count,
      percentage: (count / cases.length) * 100
    }));
  };

  const getLocationHotspots = () => {
    const locationCounts = cases.reduce((acc, fraudCase) => {
      // Extract zone from customer ID or use mock data
      const zone = `Zone ${String.fromCharCode(65 + (parseInt(fraudCase.customerId.split('-')[1]) % 6))}`;
      acc[zone] = (acc[zone] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    return Object.entries(locationCounts)
      .map(([location, count]) => ({ location, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);
  };

  return (
    <div className="space-y-6">
      {/* Pattern Overview */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <ChartBarIcon className="h-8 w-8 text-blue-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">{patterns.length}</div>
              <div className="text-sm text-gray-600">Active Patterns</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <ExclamationTriangleIcon className="h-8 w-8 text-red-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                {patterns.filter(p => p.riskLevel === 'critical' || p.riskLevel === 'high').length}
              </div>
              <div className="text-sm text-gray-600">High Risk Patterns</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <ArrowTrendingUpIcon className="h-8 w-8 text-orange-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                {patterns.filter(p => p.trend === 'increasing').length}
              </div>
              <div className="text-sm text-gray-600">Increasing Trends</div>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg border border-gray-200">
          <div className="flex items-center">
            <div className="flex-shrink-0">
              <MapPinIcon className="h-8 w-8 text-green-600" />
            </div>
            <div className="ml-4">
              <div className="text-2xl font-bold text-gray-900">
                {new Set(patterns.flatMap(p => p.locations)).size}
              </div>
              <div className="text-sm text-gray-600">Affected Zones</div>
            </div>
          </div>
        </div>
      </div>

      {/* Time Range Filter */}
      <div className="bg-white rounded-lg border border-gray-200 p-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-gray-900">Pattern Analysis</h3>
          <div className="flex items-center space-x-2">
            <label className="text-sm font-medium text-gray-700">Time Range:</label>
            <select
              value={selectedTimeRange}
              onChange={(e) => setSelectedTimeRange(e.target.value as any)}
              className="px-3 py-1 border border-gray-300 rounded-md text-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="90d">Last 90 days</option>
              <option value="1y">Last year</option>
            </select>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Fraud Type Distribution */}
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">Fraud Type Distribution</h4>
          <div className="space-y-3">
            {getTypeDistribution().map((item, index) => (
              <div key={index} className="flex items-center justify-between">
                <div className="flex items-center">
                  <div className={`w-3 h-3 rounded-full mr-3 ${
                    index === 0 ? 'bg-red-500' :
                    index === 1 ? 'bg-orange-500' :
                    index === 2 ? 'bg-yellow-500' : 'bg-blue-500'
                  }`}></div>
                  <span className="text-sm text-gray-700 capitalize">{item.type}</span>
                </div>
                <div className="flex items-center space-x-2">
                  <span className="text-sm font-medium text-gray-900">{item.count}</span>
                  <span className="text-xs text-gray-500">({item.percentage.toFixed(1)}%)</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Location Hotspots */}
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">Location Hotspots</h4>
          <div className="space-y-3">
            {getLocationHotspots().map((item, index) => (
              <div key={index} className="flex items-center justify-between">
                <div className="flex items-center">
                  <MapPinIcon className="h-4 w-4 text-gray-400 mr-2" />
                  <span className="text-sm text-gray-700">{item.location}</span>
                </div>
                <div className="flex items-center space-x-2">
                  <span className="text-sm font-medium text-gray-900">{item.count} cases</span>
                  <div className="w-16 bg-gray-200 rounded-full h-2">
                    <div 
                      className="bg-red-500 h-2 rounded-full" 
                      style={{ width: `${(item.count / Math.max(...getLocationHotspots().map(h => h.count))) * 100}%` }}
                    ></div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Pattern Details */}
      <div className="bg-white rounded-lg border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900">Detected Patterns</h3>
        </div>

        <div className="divide-y divide-gray-200">
          {patterns.map((pattern) => {
            const TrendIcon = getTrendIcon(pattern.trend);
            
            return (
              <div key={pattern.id} className="px-6 py-4 hover:bg-gray-50">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <h4 className="text-sm font-medium text-gray-900 capitalize">
                        {pattern.type.replace('_', ' ')} Pattern
                      </h4>
                      <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${getRiskLevelColor(pattern.riskLevel)}`}>
                        {pattern.riskLevel.toUpperCase()}
                      </span>
                      <div className={`flex items-center ${getTrendColor(pattern.trend)}`}>
                        <TrendIcon className="h-4 w-4 mr-1" />
                        <span className="text-xs font-medium capitalize">{pattern.trend}</span>
                      </div>
                    </div>

                    <p className="text-sm text-gray-600 mb-3">{pattern.description}</p>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-gray-500">
                      <div>
                        <span className="font-medium">Frequency:</span> {pattern.frequency} cases
                      </div>
                      <div>
                        <span className="font-medium">Locations:</span> {pattern.locations.join(', ')}
                      </div>
                      <div>
                        <span className="font-medium">Time Pattern:</span> {pattern.timePattern}
                      </div>
                    </div>
                  </div>

                  <div className="ml-4">
                    <button
                      onClick={() => setSelectedPattern(pattern)}
                      className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-xs font-medium rounded text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                    >
                      View Details
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Pattern Detail Modal */}
      {selectedPattern && (
        <div className="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50">
          <div className="relative top-20 mx-auto p-5 border w-11/12 md:w-3/4 lg:w-1/2 shadow-lg rounded-md bg-white">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-gray-900 capitalize">
                {selectedPattern.type.replace('_', ' ')} Pattern Details
              </h3>
              <button
                onClick={() => setSelectedPattern(null)}
                className="text-gray-400 hover:text-gray-600 text-2xl font-bold"
              >
                ×
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <h4 className="font-medium text-gray-900 mb-2">Pattern Description</h4>
                <p className="text-sm text-gray-600 bg-gray-50 p-3 rounded-lg">
                  {selectedPattern.description}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <h4 className="font-medium text-gray-900 mb-2">Pattern Statistics</h4>
                  <div className="bg-gray-50 p-3 rounded-lg space-y-2">
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Frequency:</span>
                      <span className="text-sm font-medium">{selectedPattern.frequency} cases</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Risk Level:</span>
                      <span className={`text-sm font-medium ${
                        selectedPattern.riskLevel === 'critical' ? 'text-red-600' :
                        selectedPattern.riskLevel === 'high' ? 'text-orange-600' :
                        selectedPattern.riskLevel === 'medium' ? 'text-yellow-600' :
                        'text-green-600'
                      }`}>
                        {selectedPattern.riskLevel.toUpperCase()}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-gray-600">Trend:</span>
                      <span className={`text-sm font-medium capitalize ${getTrendColor(selectedPattern.trend)}`}>
                        {selectedPattern.trend}
                      </span>
                    </div>
                  </div>
                </div>

                <div>
                  <h4 className="font-medium text-gray-900 mb-2">Affected Areas</h4>
                  <div className="bg-gray-50 p-3 rounded-lg">
                    <div className="space-y-1">
                      {selectedPattern.locations.map((location, index) => (
                        <div key={index} className="flex items-center text-sm text-gray-600">
                          <MapPinIcon className="h-4 w-4 mr-2" />
                          {location}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              <div>
                <h4 className="font-medium text-gray-900 mb-2">Time Pattern</h4>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <div className="flex items-center text-sm text-gray-600">
                    <ClockIcon className="h-4 w-4 mr-2" />
                    {selectedPattern.timePattern}
                  </div>
                </div>
              </div>

              <div>
                <h4 className="font-medium text-gray-900 mb-2">Related Cases</h4>
                <div className="bg-gray-50 p-3 rounded-lg">
                  <div className="text-sm text-gray-600">
                    {selectedPattern.relatedCases.length} related cases found
                  </div>
                  <div className="mt-2 space-y-1">
                    {selectedPattern.relatedCases.slice(0, 3).map((caseId, index) => (
                      <div key={index} className="text-xs text-gray-500 font-mono">
                        Case #{caseId.slice(-8).toUpperCase()}
                      </div>
                    ))}
                    {selectedPattern.relatedCases.length > 3 && (
                      <div className="text-xs text-gray-500">
                        +{selectedPattern.relatedCases.length - 3} more cases
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>

            <div className="flex justify-end space-x-3 pt-4 border-t border-gray-200 mt-6">
              <button
                onClick={() => setSelectedPattern(null)}
                className="px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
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