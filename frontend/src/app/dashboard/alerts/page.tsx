"use client";

import { useState } from 'react';
import { Alert } from '@/types';
import { AlertList, AlertFilters, AlertDetail, AlertDashboard } from '@/components/alerts';

export default function AlertsPage() {
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [activeView, setActiveView] = useState<'dashboard' | 'list'>('dashboard');

  const handleAlertSelect = (alert: Alert) => {
    setSelectedAlert(alert);
  };

  const handleFiltersChange = (newFilters: any) => {
    setFilters(newFilters);
  };

  const handleCloseDetail = () => {
    setSelectedAlert(null);
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">System Alerts</h1>
          <p className="text-gray-600">Monitor and manage system alerts and investigations</p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={() => setActiveView('dashboard')}
            className={`px-4 py-2 rounded-md text-sm font-medium ${
              activeView === 'dashboard'
                ? 'bg-blue-600 text-white'
                : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
            }`}
          >
            Dashboard
          </button>
          <button
            onClick={() => setActiveView('list')}
            className={`px-4 py-2 rounded-md text-sm font-medium ${
              activeView === 'list'
                ? 'bg-blue-600 text-white'
                : 'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50'
            }`}
          >
            Alert List
          </button>
        </div>
      </div>

      {activeView === 'dashboard' && (
        <AlertDashboard />
      )}

      {activeView === 'list' && (
        <>
          <AlertFilters onFiltersChange={handleFiltersChange} />
          <AlertList
            onAlertSelect={handleAlertSelect}
            filters={filters}
          />
        </>
      )}

      {selectedAlert && (
        <AlertDetail
          alert={selectedAlert}
          onClose={handleCloseDetail}
          onUpdate={() => {
            // TODO: Refresh the list after updates
            handleCloseDetail();
          }}
        />
      )}
    </div>
  );
}