"use client";

import React, { useState } from 'react';
import LoadForecastChart from '@/components/analytics/LoadForecastChart';
import CustomerSegmentationChart from '@/components/analytics/CustomerSegmentationChart';
import KPIDashboard from '@/components/analytics/KPIDashboard';

export default function AnalyticsPage() {
  const [selectedTimeRange, setSelectedTimeRange] = useState('24h');
  const [selectedZone, setSelectedZone] = useState<string | undefined>(undefined);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Analytics & Reporting</h1>
          <p className="text-gray-600">Load forecasting, customer segmentation, and KPI dashboards with drill-down capabilities</p>
        </div>
        
        {/* Time Range Selector */}
        <div className="flex items-center space-x-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Time Range</label>
            <select
              value={selectedTimeRange}
              onChange={(e) => setSelectedTimeRange(e.target.value)}
              className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
            >
              <option value="24h">Last 24 Hours</option>
              <option value="7d">Last 7 Days</option>
              <option value="30d">Last 30 Days</option>
            </select>
          </div>
          
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Zone Filter</label>
            <select
              value={selectedZone || ''}
              onChange={(e) => setSelectedZone(e.target.value || undefined)}
              className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
            >
              <option value="">All Zones</option>
              <option value="zone_1">Zone 1 - Urban</option>
              <option value="zone_2">Zone 2 - Suburban</option>
              <option value="zone_3">Zone 3 - Industrial</option>
              <option value="zone_4">Zone 4 - Rural</option>
            </select>
          </div>
        </div>
      </div>

      {/* KPI Dashboard - Interactive with drill-down capabilities */}
      <KPIDashboard timeRange={selectedTimeRange} />

      {/* Load Forecasting - 90% accuracy target */}
      <LoadForecastChart 
        zoneId={selectedZone}
        forecastHorizon={selectedTimeRange === '24h' ? 24 : selectedTimeRange === '7d' ? 168 : 720}
      />

      {/* Customer Segmentation - Behavioral profiles */}
      <CustomerSegmentationChart />

      {/* Additional Analytics Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Consumption Trends */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Consumption Trends</h3>
          <div className="bg-gray-50 h-64 rounded-lg flex items-center justify-center">
            <div className="text-center">
              <div className="text-gray-500 mb-2">📈 Trend Analysis</div>
              <p className="text-sm text-gray-600">
                Historical consumption patterns and forecasting accuracy metrics
              </p>
            </div>
          </div>
        </div>

        {/* Network Optimization Recommendations */}
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Network Optimization</h3>
          <div className="bg-gray-50 h-64 rounded-lg flex items-center justify-center">
            <div className="text-center">
              <div className="text-gray-500 mb-2">🔧 Optimization</div>
              <p className="text-sm text-gray-600">
                AI-powered recommendations for grid optimization based on consumption patterns
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Performance Summary */}
      <div className="bg-white rounded-lg shadow p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Analytics Performance Summary</h3>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="text-center p-4 bg-green-50 rounded-lg">
            <div className="text-2xl font-bold text-green-600">92%</div>
            <div className="text-sm text-green-800">Load Forecast Accuracy</div>
            <div className="text-xs text-gray-500">Target: 90%</div>
          </div>
          <div className="text-center p-4 bg-blue-50 rounded-lg">
            <div className="text-2xl font-bold text-blue-600">4</div>
            <div className="text-sm text-blue-800">Customer Segments</div>
            <div className="text-xs text-gray-500">Behavioral Profiles</div>
          </div>
          <div className="text-center p-4 bg-purple-50 rounded-lg">
            <div className="text-2xl font-bold text-purple-600">Daily</div>
            <div className="text-sm text-purple-800">Automated Reports</div>
            <div className="text-xs text-gray-500">KPI Generation</div>
          </div>
          <div className="text-center p-4 bg-orange-50 rounded-lg">
            <div className="text-2xl font-bold text-orange-600">100%</div>
            <div className="text-sm text-orange-800">Interactive Dashboards</div>
            <div className="text-xs text-gray-500">Drill-down Capable</div>
          </div>
        </div>
      </div>
    </div>
  );
}