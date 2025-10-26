"use client";

import { useEffect, useState } from "react";
import DashboardOverview from "@/components/dashboard/DashboardOverview";
import { apiClient } from "@/lib/api";

export default function DashboardPage() {
  const [dashboardData, setDashboardData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    try {
      setIsLoading(true);
      // For now, use mock data since the backend endpoints are still being developed
      // In production, this would fetch from actual API endpoints
      const mockData = {
        networkStatus: {
          totalMeters: 12450,
          onlineMeters: 11890,
          offlineMeters: 560,
          networkCoverage: 95.5,
        },
        consumption: {
          totalConsumption: 2847.6,
          peakDemand: 456.2,
          averageLoad: 234.8,
          loadFactor: 0.85,
        },
        alerts: {
          totalAlerts: 23,
          criticalAlerts: 3,
          warningAlerts: 12,
          infoAlerts: 8,
        },
        fraud: {
          suspiciousActivities: 7,
          confirmedFraud: 2,
          investigationsPending: 5,
          recoveredAmount: 15420.50,
        },
        maintenance: {
          scheduledMaintenance: 15,
          urgentRepairs: 4,
          equipmentHealth: 92.3,
          predictedFailures: 2,
        },
      };

      setDashboardData(mockData);
    } catch (err) {
      setError("Failed to load dashboard data");
      console.error("Dashboard data loading error:", err);
    } finally {
      setIsLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="loading-spinner"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="alert alert-error">
        {error}
        <button 
          onClick={loadDashboardData}
          className="ml-4 btn-secondary"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Dashboard Overview</h1>
        <p className="text-gray-600">Real-time monitoring of EDG network operations</p>
      </div>
      
      <DashboardOverview data={dashboardData} />
    </div>
  );
}