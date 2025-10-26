"use client";

import React, { useState, useEffect } from 'react';
import { apiClient } from '@/lib/api';

interface CustomerSegment {
  id: string;
  name: string;
  description: string;
  customer_count: number;
  avg_consumption: number;
  characteristics: string[];
  customers: string[];
}

interface BehaviorPattern {
  pattern: string;
  frequency: number;
  percentage: number;
  description: string;
}

interface SegmentationData {
  segments: CustomerSegment[];
  behavior_patterns: BehaviorPattern[];
  total_customers: number;
  generated_at: string;
}

export default function CustomerSegmentationChart() {
  const [segmentationData, setSegmentationData] = useState<SegmentationData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedSegment, setSelectedSegment] = useState<CustomerSegment | null>(null);

  useEffect(() => {
    loadSegmentationData();
  }, []);

  const loadSegmentationData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const response = await apiClient.getCustomerSegmentation();
      
      if (response.error) {
        setError(response.error);
      } else {
        setSegmentationData(response.data as SegmentationData);
      }
    } catch (err) {
      setError('Failed to load segmentation data');
      console.error('Customer segmentation error:', err);
    } finally {
      setLoading(false);
    }
  };

  const getSegmentColor = (index: number) => {
    const colors = [
      'bg-blue-500',
      'bg-green-500', 
      'bg-yellow-500',
      'bg-purple-500',
      'bg-red-500',
      'bg-indigo-500'
    ];
    return colors[index % colors.length];
  };

  const getSegmentLightColor = (index: number) => {
    const colors = [
      'bg-blue-100',
      'bg-green-100',
      'bg-yellow-100', 
      'bg-purple-100',
      'bg-red-100',
      'bg-indigo-100'
    ];
    return colors[index % colors.length];
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-1/3 mb-4"></div>
          <div className="grid grid-cols-2 gap-4">
            <div className="h-64 bg-gray-200 rounded"></div>
            <div className="h-64 bg-gray-200 rounded"></div>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Customer Segmentation</h3>
        <div className="text-center py-8">
          <div className="text-red-500 mb-2">⚠️ Error Loading Segmentation</div>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={loadSegmentationData}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!segmentationData) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Customer Segmentation</h3>
        <div className="text-center py-8 text-gray-500">
          No segmentation data available
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex justify-between items-start mb-6">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Customer Segmentation</h3>
          <p className="text-sm text-gray-600">
            Behavioral profiles for {segmentationData.total_customers.toLocaleString()} customers
          </p>
        </div>
        <div className="text-right">
          <div className="text-sm text-gray-500">Generated</div>
          <div className="text-sm font-medium">
            {new Date(segmentationData.generated_at).toLocaleString()}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Segment Distribution */}
        <div>
          <h4 className="text-md font-semibold text-gray-800 mb-4">Customer Segments</h4>
          
          {/* Pie Chart Representation */}
          <div className="relative w-48 h-48 mx-auto mb-4">
            <svg width="192" height="192" className="transform -rotate-90">
              {segmentationData.segments.map((segment, index) => {
                const percentage = (segment.customer_count / segmentationData.total_customers) * 100;
                const circumference = 2 * Math.PI * 80;
                const strokeDasharray = `${(percentage / 100) * circumference} ${circumference}`;
                const strokeDashoffset = -index * (circumference / segmentationData.segments.length);
                
                return (
                  <circle
                    key={segment.id}
                    cx="96"
                    cy="96"
                    r="80"
                    fill="none"
                    stroke={getSegmentColor(index).replace('bg-', '#')}
                    strokeWidth="20"
                    strokeDasharray={strokeDasharray}
                    strokeDashoffset={strokeDashoffset}
                    className="cursor-pointer hover:opacity-80"
                    onClick={() => setSelectedSegment(segment)}
                  />
                );
              })}
            </svg>
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">
                  {segmentationData.total_customers.toLocaleString()}
                </div>
                <div className="text-sm text-gray-500">Total</div>
              </div>
            </div>
          </div>

          {/* Segment Legend */}
          <div className="space-y-2">
            {segmentationData.segments.map((segment, index) => (
              <div
                key={segment.id}
                className={`p-3 rounded-lg cursor-pointer transition-colors ${
                  selectedSegment?.id === segment.id 
                    ? getSegmentLightColor(index) + ' border-2 border-gray-300'
                    : 'hover:bg-gray-50'
                }`}
                onClick={() => setSelectedSegment(segment)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center">
                    <div className={`w-4 h-4 rounded ${getSegmentColor(index)} mr-3`}></div>
                    <div>
                      <div className="font-medium text-gray-900">{segment.name}</div>
                      <div className="text-sm text-gray-600">{segment.description}</div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-semibold text-gray-900">
                      {segment.customer_count.toLocaleString()}
                    </div>
                    <div className="text-sm text-gray-500">
                      {((segment.customer_count / segmentationData.total_customers) * 100).toFixed(1)}%
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Segment Details or Behavior Patterns */}
        <div>
          {selectedSegment ? (
            <div>
              <h4 className="text-md font-semibold text-gray-800 mb-4">
                {selectedSegment.name} Details
              </h4>
              
              <div className="space-y-4">
                <div className="bg-gray-50 p-4 rounded-lg">
                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <div className="text-2xl font-bold text-blue-600">
                        {selectedSegment.customer_count.toLocaleString()}
                      </div>
                      <div className="text-sm text-gray-500">Customers</div>
                    </div>
                    <div>
                      <div className="text-2xl font-bold text-green-600">
                        {selectedSegment.avg_consumption.toFixed(1)}
                      </div>
                      <div className="text-sm text-gray-500">Avg kWh</div>
                    </div>
                  </div>
                  
                  <p className="text-gray-700 mb-3">{selectedSegment.description}</p>
                  
                  <div>
                    <div className="text-sm font-medium text-gray-800 mb-2">Characteristics:</div>
                    <div className="flex flex-wrap gap-2">
                      {selectedSegment.characteristics.map((char, index) => (
                        <span
                          key={index}
                          className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded-full"
                        >
                          {char}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
                
                <button
                  onClick={() => setSelectedSegment(null)}
                  className="text-blue-600 hover:text-blue-800 text-sm"
                >
                  ← Back to overview
                </button>
              </div>
            </div>
          ) : (
            <div>
              <h4 className="text-md font-semibold text-gray-800 mb-4">Behavior Patterns</h4>
              
              <div className="space-y-3">
                {segmentationData.behavior_patterns.map((pattern, index) => (
                  <div key={index} className="border rounded-lg p-4">
                    <div className="flex justify-between items-start mb-2">
                      <div className="font-medium text-gray-900">{pattern.pattern}</div>
                      <div className="text-sm font-semibold text-blue-600">
                        {pattern.percentage}%
                      </div>
                    </div>
                    
                    <div className="w-full bg-gray-200 rounded-full h-2 mb-2">
                      <div
                        className="bg-blue-500 h-2 rounded-full"
                        style={{ width: `${pattern.percentage}%` }}
                      ></div>
                    </div>
                    
                    <div className="text-sm text-gray-600">
                      {pattern.description} ({pattern.frequency} customers)
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}