"use client";

import React, { useState, useEffect } from 'react';
import { PMValidationResult, AlgorithmPerformance } from '../../types';
import { apiClient } from '../../lib/api';

export default function ValidationDashboard() {
  const [validationResults, setValidationResults] = useState<PMValidationResult[]>([]);
  const [performanceMetrics, setPerformanceMetrics] = useState<AlgorithmPerformance | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('results');

  useEffect(() => {
    loadValidationData();
  }, []);

  const loadValidationData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Load validation results
      const resultsResponse = await apiClient.getValidationResults();
      if (resultsResponse.data) {
        setValidationResults(resultsResponse.data as PMValidationResult[]);
      }

      // Load performance metrics
      const metricsResponse = await apiClient.getAlgorithmPerformance();
      if (metricsResponse.data) {
        setPerformanceMetrics(metricsResponse.data as AlgorithmPerformance);
      }

    } catch (err) {
      setError('Failed to load validation data');
    } finally {
      setLoading(false);
    }
  };

  const runValidationTest = async () => {
    try {
      const response = await apiClient.runValidationTest();
      if (response.error) {
        alert(`Validation test failed: ${response.error}`);
      } else {
        alert('Validation test completed successfully');
        loadValidationData(); // Refresh data
      }
    } catch (err) {
      alert('Failed to run validation test');
    }
  };

  const updateAlgorithmConfig = async (config: any) => {
    try {
      const response = await apiClient.updateAlgorithmConfig(config);
      if (response.error) {
        alert(`Configuration update failed: ${response.error}`);
      } else {
        alert('Algorithm configuration updated successfully');
        loadValidationData(); // Refresh data
      }
    } catch (err) {
      alert('Failed to update algorithm configuration');
    }
  };

  const tabs = [
    { id: 'results', label: 'Validation Results', icon: '📊' },
    { id: 'performance', label: 'Performance Metrics', icon: '📈' },
    { id: 'configuration', label: 'Configuration', icon: '⚙️' },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">Algorithm Validation & Testing</h2>
          <p className="text-gray-600">Monitor predictive maintenance algorithm performance and accuracy</p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={runValidationTest}
            className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
          >
            Run Validation Test
          </button>
          <button
            onClick={loadValidationData}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
          >
            Refresh Data
          </button>
        </div>
      </div>

      {error && (
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
          {error}
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              <span className="mr-2">{tab.icon}</span>
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      <div className="mt-6">
        {activeTab === 'results' && (
          <ValidationResultsTab results={validationResults} />
        )}

        {activeTab === 'performance' && (
          <PerformanceMetricsTab metrics={performanceMetrics} />
        )}

        {activeTab === 'configuration' && (
          <ConfigurationTab onUpdate={updateAlgorithmConfig} />
        )}
      </div>
    </div>
  );
}

interface ValidationResultsTabProps {
  results: PMValidationResult[];
}

function ValidationResultsTab({ results }: ValidationResultsTabProps) {
  const getStatusColor = (status: string) => {
    switch (status) {
      case 'passed': return 'text-green-600 bg-green-100';
      case 'failed': return 'text-red-600 bg-red-100';
      case 'warning': return 'text-yellow-600 bg-yellow-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'passed': return '✅';
      case 'failed': return '❌';
      case 'warning': return '⚠️';
      default: return '⏳';
    }
  };

  return (
    <div className="space-y-6">
      {/* Summary Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">📊</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Total Tests</p>
              <p className="text-2xl font-bold text-gray-900">{results.length}</p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">✅</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Passed</p>
              <p className="text-2xl font-bold text-green-600">
                {results.filter(r => r.status === 'passed').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">❌</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Failed</p>
              <p className="text-2xl font-bold text-red-600">
                {results.filter(r => r.status === 'failed').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <div className="flex items-center">
            <div className="text-2xl">📈</div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">Avg Accuracy</p>
              <p className="text-2xl font-bold text-blue-600">
                {results.length > 0
                  ? (results.reduce((acc, r) => acc + (r.accuracy || 0), 0) / results.length).toFixed(1)
                  : 0}%
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Validation Results Table */}
      <div className="bg-white rounded-lg shadow-md border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Validation Test Results</h3>
        </div>
        <div className="divide-y divide-gray-200">
          {results.map((result) => (
            <div key={result.test_id} className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-4">
                  <div className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(result.status)}`}>
                    {getStatusIcon(result.status)} {result.status}
                  </div>
                  <div>
                    <h4 className="text-lg font-semibold text-gray-900">{result.test_name}</h4>
                    <p className="text-sm text-gray-600">{result.algorithm_type} - {result.equipment_type}</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-sm text-gray-600">Test ID: {result.test_id}</p>
                  <p className="text-sm text-gray-600">
                    {new Date(result.timestamp).toLocaleString()}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
                <div>
                  <span className="text-gray-600">Accuracy:</span>
                  <div className="font-medium">{result.accuracy?.toFixed(2)}%</div>
                </div>
                <div>
                  <span className="text-gray-600">Precision:</span>
                  <div className="font-medium">{result.precision?.toFixed(2)}</div>
                </div>
                <div>
                  <span className="text-gray-600">Recall:</span>
                  <div className="font-medium">{result.recall?.toFixed(2)}</div>
                </div>
                <div>
                  <span className="text-gray-600">F1-Score:</span>
                  <div className="font-medium">{result.f1_score?.toFixed(2)}</div>
                </div>
              </div>

              {result.details && (
                <div className="bg-gray-50 p-4 rounded">
                  <h5 className="font-medium text-gray-900 mb-2">Test Details</h5>
                  <div className="text-sm text-gray-700 space-y-1">
                    <p><span className="font-medium">Dataset:</span> {result.details.dataset_size} samples</p>
                    <p><span className="font-medium">Training Time:</span> {result.details.training_time}s</p>
                    <p><span className="font-medium">Model Size:</span> {result.details.model_size}MB</p>
                  </div>
                </div>
              )}

              {result.error_message && (
                <div className="mt-3 p-3 bg-red-50 border border-red-200 rounded">
                  <p className="text-sm text-red-700">
                    <span className="font-medium">Error:</span> {result.error_message}
                  </p>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

interface PerformanceMetricsTabProps {
  metrics: AlgorithmPerformance | null;
}

function PerformanceMetricsTab({ metrics }: PerformanceMetricsTabProps) {
  if (!metrics) {
    return (
      <div className="text-center py-12 text-gray-500">
        <div className="text-4xl mb-4">📈</div>
        <p>No performance metrics available</p>
        <p className="text-sm">Performance data will appear here after running validation tests</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Overall Performance */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Overall Accuracy</h3>
          <div className="text-3xl font-bold text-blue-600 mb-2">
            {metrics.overall_accuracy.toFixed(1)}%
          </div>
          <div className="text-sm text-gray-600">
            ±{metrics.accuracy_confidence_interval.toFixed(1)}% confidence
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Average Response Time</h3>
          <div className="text-3xl font-bold text-green-600 mb-2">
            {metrics.average_response_time.toFixed(0)}ms
          </div>
          <div className="text-sm text-gray-600">
            P95: {metrics.response_time_p95.toFixed(0)}ms
          </div>
        </div>

        <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Model Uptime</h3>
          <div className="text-3xl font-bold text-purple-600 mb-2">
            {metrics.model_uptime_percentage.toFixed(1)}%
          </div>
          <div className="text-sm text-gray-600">
            Last 30 days
          </div>
        </div>
      </div>

      {/* Performance by Algorithm Type */}
      <div className="bg-white rounded-lg shadow-md border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Performance by Algorithm Type</h3>
        </div>
        <div className="p-6">
          <div className="space-y-4">
            {Object.entries(metrics.performance_by_algorithm).map(([algorithm, perf]: [string, any]) => (
              <div key={algorithm} className="border border-gray-200 rounded p-4">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-medium text-gray-900 capitalize">{algorithm}</h4>
                  <span className="text-sm text-gray-600">
                    {perf.test_count} tests
                  </span>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                  <div>
                    <span className="text-gray-600">Accuracy:</span>
                    <div className="font-medium">{perf.accuracy.toFixed(1)}%</div>
                  </div>
                  <div>
                    <span className="text-gray-600">Precision:</span>
                    <div className="font-medium">{perf.precision.toFixed(2)}</div>
                  </div>
                  <div>
                    <span className="text-gray-600">Recall:</span>
                    <div className="font-medium">{perf.recall.toFixed(2)}</div>
                  </div>
                  <div>
                    <span className="text-gray-600">F1-Score:</span>
                    <div className="font-medium">{perf.f1_score.toFixed(2)}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Resource Usage */}
      <div className="bg-white rounded-lg shadow-md border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Resource Usage</h3>
        </div>
        <div className="p-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-2">CPU Usage</h4>
              <div className="text-2xl font-bold text-blue-600">
                {metrics.resource_usage.cpu_usage_percentage.toFixed(1)}%
              </div>
              <div className="text-sm text-gray-600 mt-1">
                Avg: {metrics.resource_usage.cpu_usage_average.toFixed(1)}%
              </div>
            </div>
            <div>
              <h4 className="font-medium text-gray-900 mb-2">Memory Usage</h4>
              <div className="text-2xl font-bold text-green-600">
                {metrics.resource_usage.memory_usage_mb.toFixed(0)}MB
              </div>
              <div className="text-sm text-gray-600 mt-1">
                Peak: {metrics.resource_usage.memory_usage_peak_mb.toFixed(0)}MB
              </div>
            </div>
            <div>
              <h4 className="font-medium text-gray-900 mb-2">Storage Usage</h4>
              <div className="text-2xl font-bold text-purple-600">
                {metrics.resource_usage.storage_usage_gb.toFixed(1)}GB
              </div>
              <div className="text-sm text-gray-600 mt-1">
                Models: {metrics.resource_usage.model_storage_gb.toFixed(1)}GB
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

interface ConfigurationTabProps {
  onUpdate: (config: any) => void;
}

function ConfigurationTab({ onUpdate }: ConfigurationTabProps) {
  const [config, setConfig] = useState({
    model_update_frequency: 'daily',
    retraining_threshold: 0.05,
    confidence_threshold: 0.8,
    max_training_time: 3600,
    enable_auto_retraining: true,
    alert_thresholds: {
      critical: 0.9,
      warning: 0.7,
      info: 0.5
    }
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdate(config);
  };

  const inputClasses = "mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm";

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-md border border-gray-200">
        <div className="px-6 py-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Algorithm Configuration</h3>
          <p className="text-sm text-gray-600 mt-1">
            Configure predictive maintenance algorithm parameters and thresholds
          </p>
        </div>
        <form onSubmit={handleSubmit} className="p-6 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700">
                Model Update Frequency
              </label>
              <select
                className={inputClasses}
                value={config.model_update_frequency}
                onChange={(e) => setConfig(prev => ({ ...prev, model_update_frequency: e.target.value }))}
              >
                <option value="hourly">Hourly</option>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">
                Retraining Threshold
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                className={inputClasses}
                value={config.retraining_threshold}
                onChange={(e) => setConfig(prev => ({ ...prev, retraining_threshold: parseFloat(e.target.value) }))}
              />
              <p className="text-xs text-gray-500 mt-1">
                Minimum accuracy drop to trigger retraining
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium text-gray-700">
                Confidence Threshold
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                className={inputClasses}
                value={config.confidence_threshold}
                onChange={(e) => setConfig(prev => ({ ...prev, confidence_threshold: parseFloat(e.target.value) }))}
              />
              <p className="text-xs text-gray-500 mt-1">
                Minimum confidence for predictions
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700">
                Max Training Time (seconds)
              </label>
              <input
                type="number"
                min="60"
                className={inputClasses}
                value={config.max_training_time}
                onChange={(e) => setConfig(prev => ({ ...prev, max_training_time: parseInt(e.target.value) }))}
              />
            </div>
          </div>

          <div>
            <label className="flex items-center">
              <input
                type="checkbox"
                className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                checked={config.enable_auto_retraining}
                onChange={(e) => setConfig(prev => ({ ...prev, enable_auto_retraining: e.target.checked }))}
              />
              <span className="ml-2 block text-sm text-gray-900">
                Enable automatic model retraining
              </span>
            </label>
          </div>

          <div>
            <h4 className="text-sm font-medium text-gray-700 mb-3">Alert Thresholds</h4>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs text-gray-600">Critical</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  className={inputClasses}
                  value={config.alert_thresholds.critical}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    alert_thresholds: { ...prev.alert_thresholds, critical: parseFloat(e.target.value) }
                  }))}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-600">Warning</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  className={inputClasses}
                  value={config.alert_thresholds.warning}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    alert_thresholds: { ...prev.alert_thresholds, warning: parseFloat(e.target.value) }
                  }))}
                />
              </div>
              <div>
                <label className="block text-xs text-gray-600">Info</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  className={inputClasses}
                  value={config.alert_thresholds.info}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    alert_thresholds: { ...prev.alert_thresholds, info: parseFloat(e.target.value) }
                  }))}
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end pt-4 border-t border-gray-200">
            <button
              type="submit"
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
            >
              Update Configuration
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}