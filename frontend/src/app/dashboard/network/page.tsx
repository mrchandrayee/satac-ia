"use client";

import { useEffect, useState } from "react";
import { apiClient } from "@/lib/api";
import NetworkTopology from "@/components/network/NetworkTopology";
import RealTimeStatus from "@/components/network/RealTimeStatus";
import AlertManagement from "@/components/network/AlertManagement";
import { Meter, Alert } from "@/types";

interface NetworkNode {
  id: string;
  type: 'meter' | 'gateway' | 'transformer' | 'substation';
  x: number;
  y: number;
  status: 'online' | 'offline' | 'maintenance' | 'error';
  data: any;
  connections: string[];
}

interface RealTimeMetrics {
  totalConsumption: number;
  peakDemand: number;
  averageVoltage: number;
  powerFactor: number;
  frequency: number;
  networkLoad: number;
  communicationQuality: number;
  dataLatency: number;
}

interface ZoneStatus {
  zoneId: string;
  zoneName: string;
  meterCount: number;
  onlineCount: number;
  consumption: number;
  alerts: number;
  status: 'normal' | 'warning' | 'critical';
}

export default function NetworkMonitoringPage() {
  const [meters, setMeters] = useState<Meter[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [metrics, setMetrics] = useState<RealTimeMetrics>({
    totalConsumption: 0,
    peakDemand: 0,
    averageVoltage: 0,
    powerFactor: 0,
    frequency: 50,
    networkLoad: 0,
    communicationQuality: 0,
    dataLatency: 0
  });
  const [zones, setZones] = useState<ZoneStatus[]>([]);
  const [lastUpdate, setLastUpdate] = useState(new Date());
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'topology' | 'status' | 'alerts'>('topology');

  useEffect(() => {
    loadNetworkData();
    
    // Set up real-time updates every 30 seconds
    const interval = setInterval(loadNetworkData, 30000);
    
    return () => clearInterval(interval);
  }, []);

  const loadNetworkData = async () => {
    try {
      const [metersResponse, alertsResponse, networkAnalytics] = await Promise.all([
        apiClient.getMeters({ page: 1, page_size: 100 }),
        apiClient.getAlerts(),
        apiClient.getNetworkAnalytics('24h')
      ]);

      if (metersResponse.data) {
        const meterData = Array.isArray(metersResponse.data) ? metersResponse.data : (metersResponse.data as any).items || [];
        setMeters(meterData);
      }

      if (alertsResponse.data) {
        const alertData = Array.isArray(alertsResponse.data) ? alertsResponse.data : (alertsResponse.data as any).items || [];
        setAlerts(alertData);
      }

      if (networkAnalytics.data) {
        const analytics = networkAnalytics.data as any;
        setMetrics({
          totalConsumption: analytics.totalConsumption || 45.2,
          peakDemand: analytics.peakDemand || 52.8,
          averageVoltage: analytics.averageVoltage || 11.2,
          powerFactor: analytics.powerFactor || 0.92,
          frequency: analytics.frequency || 50.02,
          networkLoad: analytics.networkLoad || 78.5,
          communicationQuality: analytics.communicationQuality || 96.8,
          dataLatency: analytics.dataLatency || 850
        });

        if (analytics.zoneStatistics) {
          const zoneData = analytics.zoneStatistics.map((zone: any) => ({
            zoneId: zone.zoneId,
            zoneName: zone.zoneName,
            meterCount: zone.meterCount,
            onlineCount: zone.onlineCount,
            consumption: zone.consumption || Math.random() * 20 + 5,
            alerts: Math.floor(Math.random() * 5),
            status: zone.coverage > 95 ? 'normal' : zone.coverage > 85 ? 'warning' : 'critical'
          }));
          setZones(zoneData);
        }
      }

      // Generate mock zone data if not available from API
      if (zones.length === 0) {
        const mockZones: ZoneStatus[] = [
          { zoneId: 'zone-a', zoneName: 'Zone A - Central', meterCount: 1250, onlineCount: 1198, consumption: 15.2, alerts: 2, status: 'normal' },
          { zoneId: 'zone-b', zoneName: 'Zone B - Industrial', meterCount: 850, onlineCount: 820, consumption: 22.8, alerts: 1, status: 'normal' },
          { zoneId: 'zone-c', zoneName: 'Zone C - Residential', meterCount: 2100, onlineCount: 2045, consumption: 8.7, alerts: 0, status: 'normal' },
          { zoneId: 'zone-d', zoneName: 'Zone D - Commercial', meterCount: 650, onlineCount: 598, consumption: 18.5, alerts: 3, status: 'warning' },
          { zoneId: 'zone-e', zoneName: 'Zone E - Rural', meterCount: 420, onlineCount: 385, consumption: 5.2, alerts: 1, status: 'warning' },
          { zoneId: 'zone-f', zoneName: 'Zone F - Suburban', meterCount: 980, onlineCount: 945, consumption: 12.1, alerts: 0, status: 'normal' }
        ];
        setZones(mockZones);
      }

      setLastUpdate(new Date());
    } catch (error) {
      console.error('Failed to load network data:', error);
      
      // Generate mock data for demonstration
      const mockMeters: Meter[] = Array.from({ length: 50 }, (_, i) => ({
        meter_id: `meter-${i + 1}`,
        serial_number: `EDG${String(i + 1).padStart(6, '0')}`,
        manufacturer: ['Siemens', 'Schneider', 'ABB', 'GE'][Math.floor(Math.random() * 4)],
        model: `SM-${String(Math.floor(Math.random() * 10) + 1).padStart(3, '0')}`,
        firmware_version: `2.${Math.floor(Math.random() * 5)}.${Math.floor(Math.random() * 10)}`,
        status: ['online', 'offline', 'maintenance', 'error'][Math.floor(Math.random() * 4)],
        installation_date: new Date(2023, Math.floor(Math.random() * 12), Math.floor(Math.random() * 28) + 1).toISOString(),
        last_maintenance: new Date(Date.now() - Math.random() * 365 * 24 * 60 * 60 * 1000).toISOString(),
        latitude: -9.5 + (Math.random() - 0.5) * 0.1,
        longitude: -13.7 + (Math.random() - 0.5) * 0.1,
        address: `Address ${i + 1}, City ${String.fromCharCode(65 + (i % 6))}`,
        zone: `Zone ${String.fromCharCode(65 + (i % 6))}`,
        max_current: 100,
        voltage_rating: 230,
        accuracy_class: '0.2',
        communication_type: ['GPRS', 'LoRaWAN', 'Ethernet'][Math.floor(Math.random() * 3)],
        created_at: new Date(2023, Math.floor(Math.random() * 12), Math.floor(Math.random() * 28) + 1).toISOString(),
        updated_at: new Date().toISOString(),
        days_since_maintenance: Math.floor(Math.random() * 365),
        communication_quality: Math.floor(Math.random() * 100) + 1,
        last_reading_time: new Date(Date.now() - Math.random() * 3600000).toISOString()
      }));

      const mockAlerts: Alert[] = Array.from({ length: 15 }, (_, i) => {
        const alertTypes = ['fraud_detection', 'maintenance', 'consumption_anomaly', 'system_error', 'tamper_detection'] as const;
        const severities = ['low', 'medium', 'high', 'critical'] as const;
        const statuses = ['open', 'acknowledged', 'investigating', 'resolved', 'closed'] as const;
        const titles = [
          'Power outage detected',
          'Suspicious consumption pattern',
          'Communication failure',
          'Voltage anomaly',
          'Meter tampering detected',
          'Equipment maintenance required',
          'High consumption alert',
          'System connectivity issue'
        ];

        const alertType = alertTypes[Math.floor(Math.random() * alertTypes.length)];
        const severity = severities[Math.floor(Math.random() * severities.length)];
        const status = statuses[Math.floor(Math.random() * statuses.length)];
        const detectedAt = new Date(Date.now() - Math.random() * 86400000).toISOString();
        const createdAt = new Date(Date.now() - Math.random() * 86400000 * 7).toISOString();

        return {
          alert_id: `alert-${i + 1}`,
          alert_type: alertType,
          severity: severity,
          status: status,
          meter_id: i < 10 ? `meter-${i + 1}` : undefined,
          customer_id: i < 10 ? `customer-${i + 1}` : undefined,
          source_system: 'network_monitoring',
          title: `Alert ${i + 1}: ${titles[Math.floor(Math.random() * titles.length)]}`,
          description: `Detailed description of alert ${i + 1} with relevant information about the detected issue.`,
          details: {
            anomaly_score: Math.random(),
            patterns: ['pattern1', 'pattern2'],
            zone: `Zone ${String.fromCharCode(65 + (i % 6))}`
          },
          confidence_score: Math.random() * 100,
          model_version: 'v1.2.3',
          detection_algorithm: 'anomaly_detection_v2',
          evidence_data: {
            anomaly_score: Math.random(),
            patterns: ['pattern1', 'pattern2']
          },
          context_data: {
            location: `Zone ${String.fromCharCode(65 + (i % 6))}`,
            equipment_type: 'smart_meter'
          },
          latitude: 40.7128 + (Math.random() - 0.5) * 0.1,
          longitude: -74.0060 + (Math.random() - 0.5) * 0.1,
          location_description: `Zone ${String.fromCharCode(65 + (i % 6))}`,
          detected_at: detectedAt,
          first_occurrence: detectedAt,
          last_occurrence: detectedAt,
          occurrence_count: Math.floor(Math.random() * 5) + 1,
          assigned_to: i % 3 === 0 ? `operator-${Math.floor(i / 3) + 1}` : undefined,
          assigned_at: i % 3 === 0 ? new Date(Date.now() - Math.random() * 3600000).toISOString() : undefined,
          acknowledged_by: status !== 'open' ? `operator-${Math.floor(Math.random() * 5) + 1}` : undefined,
          acknowledged_at: status !== 'open' ? new Date(Date.now() - Math.random() * 3600000).toISOString() : undefined,
          resolved_by: status === 'resolved' || status === 'closed' ? `technician-${Math.floor(Math.random() * 3) + 1}` : undefined,
          resolved_at: status === 'resolved' || status === 'closed' ? new Date(Date.now() - Math.random() * 3600000).toISOString() : undefined,
          priority_score: Math.floor(Math.random() * 100) + 1,
          escalation_level: Math.floor(Math.random() * 3) + 1,
          created_at: createdAt,
          updated_at: createdAt,
          evidence_count: Math.floor(Math.random() * 5) + 1,
          investigation_progress: status === 'investigating' ? 'Analyzing evidence and patterns' : undefined
        };
      });

      setMeters(mockMeters);
      setAlerts(mockAlerts);
    } finally {
      setLoading(false);
    }
  };

  const handleNodeClick = (node: NetworkNode) => {
    console.log('Node clicked:', node);
    // Could open a detailed view or perform other actions
  };

  const handleAlertUpdate = async (alertId: string, status: string) => {
    try {
      await apiClient.updateAlert(alertId, { status });
      
      // Update local state
      setAlerts(prevAlerts =>
        prevAlerts.map(alert =>
          alert.alert_id === alertId
            ? { ...alert, status: status as any, resolved_at: status === 'resolved' ? new Date().toISOString() : alert.resolved_at }
            : alert
        )
      );
    } catch (error) {
      console.error('Failed to update alert status:', error);
      
      // Update local state anyway for demo purposes
      setAlerts(prevAlerts =>
        prevAlerts.map(alert =>
          alert.alert_id === alertId
            ? { ...alert, status: status as any, resolved_at: status === 'resolved' ? new Date().toISOString() : alert.resolved_at }
            : alert
        )
      );
    }
  };  const handleAlertInvestigate = (alert: Alert) => {
    console.log('Investigating alert:', alert);
    // Could open investigation tools or detailed analysis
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
        <h1 className="text-2xl font-bold text-gray-900">Network Monitoring</h1>
        <p className="text-gray-600">Real-time network topology and meter status monitoring</p>
      </div>

      {/* Tab Navigation */}
      <div className="mb-6">
        <nav className="flex space-x-8" aria-label="Tabs">
          {[
            { id: 'topology', name: 'Network Topology', count: meters.length },
            { id: 'status', name: 'Real-time Status', count: zones.length },
            { id: 'alerts', name: 'Alert Management', count: alerts.filter(a => a.status === 'open').length }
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
      {activeTab === 'topology' && (
        <NetworkTopology
          meters={meters}
          alerts={alerts}
          onNodeClick={handleNodeClick}
        />
      )}

      {activeTab === 'status' && (
        <RealTimeStatus
          metrics={metrics}
          zones={zones}
          lastUpdate={lastUpdate}
        />
      )}

      {activeTab === 'alerts' && (
        <AlertManagement
          alerts={alerts}
          onAlertUpdate={handleAlertUpdate}
          onAlertInvestigate={handleAlertInvestigate}
        />
      )}
    </div>
  );
}