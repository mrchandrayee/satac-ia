"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import {
  EquipmentHealthCard,
  SensorDataForm,
  RULPredictionCard,
  FailurePredictionCard,
  WorkOrderManager,
  SensorManager,
  ValidationDashboard
} from '../../../components/predictive-maintenance';
import { EquipmentHealth, RULPrediction, FailurePrediction, HealthSummary } from '../../../types';
import { apiClient } from '../../../lib/api';

export default function MaintenancePage() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState('overview');
  const [equipmentHealth, setEquipmentHealth] = useState<EquipmentHealth[]>([]);
  const [healthSummary, setHealthSummary] = useState<HealthSummary | null>(null);
  const [rulPredictions, setRulPredictions] = useState<RULPrediction[]>([]);
  const [failurePredictions, setFailurePredictions] = useState<FailurePrediction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showSensorForm, setShowSensorForm] = useState(false);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Load health summary
      const summaryResponse = await apiClient.getHealthSummary();
      if (summaryResponse.data) {
        setHealthSummary(summaryResponse.data as HealthSummary);
      }

      // Load equipment health data (mock data for now since we don't have a list endpoint)
      // In a real implementation, you'd have an endpoint to get all equipment health
      setEquipmentHealth([]);

      // Load predictions for critical equipment
      if (healthSummary?.critical_equipment) {
        const rulPromises = healthSummary.critical_equipment.map((eq: any) =>
          apiClient.getRULPrediction(eq.equipment_id)
        );
        const failurePromises = healthSummary.critical_equipment.map((eq: any) =>
          apiClient.getFailurePrediction(eq.equipment_id)
        );

        const [rulResults, failureResults] = await Promise.all([
          Promise.all(rulPromises),
          Promise.all(failurePromises)
        ]);

        setRulPredictions(rulResults.map((r: any) => r.data).filter(Boolean) as RULPrediction[]);
        setFailurePredictions(failureResults.map((r: any) => r.data).filter(Boolean) as FailurePrediction[]);
      }

    } catch (err) {
      setError('Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: '📊' },
    { id: 'equipment', label: 'Equipment Health', icon: '⚙️' },
    { id: 'predictions', label: 'Predictions', icon: '🔮' },
    { id: 'work-orders', label: 'Work Orders', icon: '📋' },
    { id: 'sensors', label: 'Sensors', icon: '📡' },
    { id: 'validation', label: 'Validation', icon: '✅' },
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
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Predictive Maintenance</h1>
          <p className="text-gray-600">Monitor equipment health and manage maintenance activities</p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={() => setShowSensorForm(true)}
            className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
          >
            Submit Sensor Data
          </button>
          <button
            onClick={loadDashboardData}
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
        {activeTab === 'overview' && (
          <div className="space-y-6">
            {/* Health Summary Cards */}
            {healthSummary && (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
                  <div className="flex items-center">
                    <div className="text-2xl">🏭</div>
                    <div className="ml-4">
                      <p className="text-sm font-medium text-gray-600">Total Equipment</p>
                      <p className="text-2xl font-bold text-gray-900">{healthSummary.total_equipment}</p>
                    </div>
                  </div>
                </div>

                <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
                  <div className="flex items-center">
                    <div className="text-2xl">🟢</div>
                    <div className="ml-4">
                      <p className="text-sm font-medium text-gray-600">Healthy</p>
                      <p className="text-2xl font-bold text-green-600">
                        {healthSummary.health_distribution.excellent || 0}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
                  <div className="flex items-center">
                    <div className="text-2xl">🟡</div>
                    <div className="ml-4">
                      <p className="text-sm font-medium text-gray-600">Warning</p>
                      <p className="text-2xl font-bold text-yellow-600">
                        {(healthSummary.health_distribution.good || 0) + (healthSummary.health_distribution.fair || 0)}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="bg-white p-6 rounded-lg shadow-md border border-gray-200">
                  <div className="flex items-center">
                    <div className="text-2xl">🔴</div>
                    <div className="ml-4">
                      <p className="text-sm font-medium text-gray-600">Critical</p>
                      <p className="text-2xl font-bold text-red-600">
                        {healthSummary.critical_equipment.length}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Critical Equipment */}
            {healthSummary?.critical_equipment && healthSummary.critical_equipment.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold text-gray-900 mb-4">Critical Equipment</h2>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {healthSummary.critical_equipment.map((equipment: any) => (
                    <EquipmentHealthCard
                      key={equipment.equipment_id}
                      equipment={equipment}
                      onViewDetails={(id) => router.push(`/dashboard/maintenance/equipment/${id}`)}
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Maintenance Due */}
            {healthSummary?.maintenance_due && healthSummary.maintenance_due.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold text-gray-900 mb-4">Maintenance Due</h2>
                <div className="bg-white rounded-lg shadow-md border border-gray-200">
                  <div className="p-6">
                    <div className="space-y-3">
                      {healthSummary.maintenance_due.slice(0, 5).map((maintenance: any, index: number) => (
                        <div key={index} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-b-0">
                          <div>
                            <p className="font-medium text-gray-900">{maintenance.equipment_id}</p>
                            <p className="text-sm text-gray-600">{maintenance.maintenance_type} - {maintenance.priority} priority</p>
                          </div>
                          <div className="text-right">
                            <p className="text-sm font-medium text-gray-900">
                              {new Date(maintenance.recommended_date).toLocaleDateString()}
                            </p>
                            <p className="text-sm text-gray-600">${maintenance.estimated_cost}</p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'equipment' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold text-gray-900">Equipment Health</h2>
              <div className="flex space-x-3">
                <select className="px-3 py-2 border border-gray-300 rounded-md">
                  <option>All Equipment</option>
                  <option>Transformers</option>
                  <option>Generators</option>
                  <option>Circuit Breakers</option>
                </select>
                <input
                  type="text"
                  placeholder="Search equipment..."
                  className="px-3 py-2 border border-gray-300 rounded-md"
                />
              </div>
            </div>

            {equipmentHealth.length === 0 ? (
              <div className="text-center py-12 text-gray-500">
                <div className="text-4xl mb-4">⚙️</div>
                <p>No equipment health data available</p>
                <p className="text-sm">Equipment health monitoring will appear here once data is available</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {equipmentHealth.map((equipment: any) => (
                  <EquipmentHealthCard
                    key={equipment.equipment_id}
                    equipment={equipment}
                    onViewDetails={(id) => router.push(`/dashboard/maintenance/equipment/${id}`)}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'predictions' && (
          <div className="space-y-6">
            <h2 className="text-xl font-semibold text-gray-900">Predictions</h2>

            {/* RUL Predictions */}
            {rulPredictions.length > 0 && (
              <div>
                <h3 className="text-lg font-medium text-gray-900 mb-4">Remaining Useful Life</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {rulPredictions.map((prediction: any) => (
                    <RULPredictionCard key={prediction.equipment_id} prediction={prediction} />
                  ))}
                </div>
              </div>
            )}

            {/* Failure Predictions */}
            {failurePredictions.length > 0 && (
              <div>
                <h3 className="text-lg font-medium text-gray-900 mb-4">Failure Predictions</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {failurePredictions.map((prediction: any) => (
                    <FailurePredictionCard key={prediction.equipment_id} prediction={prediction} />
                  ))}
                </div>
              </div>
            )}

            {rulPredictions.length === 0 && failurePredictions.length === 0 && (
              <div className="text-center py-12 text-gray-500">
                <div className="text-4xl mb-4">🔮</div>
                <p>No predictions available</p>
                <p className="text-sm">Predictions will appear here once equipment data is processed</p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'work-orders' && (
          <WorkOrderManager />
        )}

        {activeTab === 'sensors' && (
          <SensorManager />
        )}

        {activeTab === 'validation' && (
          <ValidationDashboard />
        )}
      </div>

      {/* Sensor Data Form Modal */}
      {showSensorForm && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-6xl w-full mx-4 max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xl font-semibold text-gray-900">Submit Sensor Data</h2>
                <button
                  onClick={() => setShowSensorForm(false)}
                  className="text-gray-400 hover:text-gray-600"
                >
                  ✕
                </button>
              </div>
              <SensorDataForm
                onSuccess={() => {
                  setShowSensorForm(false);
                  loadDashboardData();
                }}
                onCancel={() => setShowSensorForm(false)}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}