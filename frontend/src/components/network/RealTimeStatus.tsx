"use client";

import { useEffect, useState } from "react";
import { 
  BoltIcon, 
  SignalIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ClockIcon
} from "@heroicons/react/24/outline";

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

interface RealTimeStatusProps {
  metrics: RealTimeMetrics;
  zones: ZoneStatus[];
  lastUpdate: Date;
}

export default function RealTimeStatus({ metrics, zones, lastUpdate }: RealTimeStatusProps) {
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(new Date());
    }, 1000);

    return () => clearInterval(timer);
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'normal': return 'text-green-600 bg-green-100';
      case 'warning': return 'text-yellow-600 bg-yellow-100';
      case 'critical': return 'text-red-600 bg-red-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'normal': return CheckCircleIcon;
      case 'warning': return ExclamationTriangleIcon;
      case 'critical': return ExclamationTriangleIcon;
      default: return ClockIcon;
    }
  };

  return (
    <div className="space-y-6">
      {/* Real-time Metrics */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Real-time System Metrics</h3>
          <div className="flex items-center text-sm text-gray-500">
            <ClockIcon className="h-4 w-4 mr-1" />
            <span>Last updated: {lastUpdate.toLocaleTimeString()}</span>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="text-center p-4 bg-blue-50 rounded-lg">
            <BoltIcon className="h-8 w-8 text-blue-600 mx-auto mb-2" />
            <div className="text-2xl font-bold text-gray-900">{metrics.totalConsumption.toFixed(1)}</div>
            <div className="text-sm text-gray-600">MW Total Load</div>
          </div>

          <div className="text-center p-4 bg-green-50 rounded-lg">
            <SignalIcon className="h-8 w-8 text-green-600 mx-auto mb-2" />
            <div className="text-2xl font-bold text-gray-900">{metrics.averageVoltage.toFixed(1)}</div>
            <div className="text-sm text-gray-600">kV Avg Voltage</div>
          </div>

          <div className="text-center p-4 bg-purple-50 rounded-lg">
            <div className="text-2xl font-bold text-gray-900">{(metrics.powerFactor * 100).toFixed(1)}%</div>
            <div className="text-sm text-gray-600">Power Factor</div>
          </div>

          <div className="text-center p-4 bg-orange-50 rounded-lg">
            <div className="text-2xl font-bold text-gray-900">{metrics.frequency.toFixed(2)}</div>
            <div className="text-sm text-gray-600">Hz Frequency</div>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="bg-gray-50 p-4 rounded-lg">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">Network Load</span>
              <span className="text-sm text-gray-500">{metrics.networkLoad.toFixed(1)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div 
                className={`h-2 rounded-full ${
                  metrics.networkLoad > 90 ? 'bg-red-500' :
                  metrics.networkLoad > 75 ? 'bg-yellow-500' : 'bg-green-500'
                }`}
                style={{ width: `${Math.min(metrics.networkLoad, 100)}%` }}
              ></div>
            </div>
          </div>

          <div className="bg-gray-50 p-4 rounded-lg">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">Communication Quality</span>
              <span className="text-sm text-gray-500">{metrics.communicationQuality.toFixed(1)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div 
                className={`h-2 rounded-full ${
                  metrics.communicationQuality > 95 ? 'bg-green-500' :
                  metrics.communicationQuality > 85 ? 'bg-yellow-500' : 'bg-red-500'
                }`}
                style={{ width: `${Math.min(metrics.communicationQuality, 100)}%` }}
              ></div>
            </div>
          </div>

          <div className="bg-gray-50 p-4 rounded-lg">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium text-gray-700">Data Latency</span>
              <span className="text-sm text-gray-500">{metrics.dataLatency.toFixed(0)}ms</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div 
                className={`h-2 rounded-full ${
                  metrics.dataLatency < 1000 ? 'bg-green-500' :
                  metrics.dataLatency < 5000 ? 'bg-yellow-500' : 'bg-red-500'
                }`}
                style={{ width: `${Math.min((10000 - metrics.dataLatency) / 100, 100)}%` }}
              ></div>
            </div>
          </div>
        </div>
      </div>

      {/* Zone Status */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Zone Status Overview</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {zones.map((zone) => {
            const StatusIcon = getStatusIcon(zone.status);
            const coverage = (zone.onlineCount / zone.meterCount) * 100;
            
            return (
              <div key={zone.zoneId} className="border border-gray-200 rounded-lg p-4">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-medium text-gray-900">{zone.zoneName}</h4>
                  <div className={`flex items-center px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(zone.status)}`}>
                    <StatusIcon className="h-3 w-3 mr-1" />
                    {zone.status.toUpperCase()}
                  </div>
                </div>

                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-gray-600">Meters:</span>
                    <span className="font-medium">{zone.onlineCount}/{zone.meterCount}</span>
                  </div>
                  
                  <div className="flex justify-between">
                    <span className="text-gray-600">Coverage:</span>
                    <span className={`font-medium ${
                      coverage > 95 ? 'text-green-600' :
                      coverage > 85 ? 'text-yellow-600' : 'text-red-600'
                    }`}>
                      {coverage.toFixed(1)}%
                    </span>
                  </div>

                  <div className="flex justify-between">
                    <span className="text-gray-600">Consumption:</span>
                    <span className="font-medium">{zone.consumption.toFixed(1)} MW</span>
                  </div>

                  <div className="flex justify-between">
                    <span className="text-gray-600">Active Alerts:</span>
                    <span className={`font-medium ${zone.alerts > 0 ? 'text-red-600' : 'text-green-600'}`}>
                      {zone.alerts}
                    </span>
                  </div>
                </div>

                <div className="mt-3">
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div 
                      className={`h-2 rounded-full ${
                        coverage > 95 ? 'bg-green-500' :
                        coverage > 85 ? 'bg-yellow-500' : 'bg-red-500'
                      }`}
                      style={{ width: `${coverage}%` }}
                    ></div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* System Health Indicators */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">System Health</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <h4 className="font-medium text-gray-900 mb-3">Communication Status</h4>
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">GPRS/LTE</span>
                <div className="flex items-center">
                  <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
                  <span className="text-sm font-medium">98.5% Active</span>
                </div>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">LoRaWAN</span>
                <div className="flex items-center">
                  <div className="w-2 h-2 bg-green-500 rounded-full mr-2"></div>
                  <span className="text-sm font-medium">96.2% Active</span>
                </div>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">Ethernet</span>
                <div className="flex items-center">
                  <div className="w-2 h-2 bg-yellow-500 rounded-full mr-2"></div>
                  <span className="text-sm font-medium">89.1% Active</span>
                </div>
              </div>
            </div>
          </div>

          <div>
            <h4 className="font-medium text-gray-900 mb-3">Data Quality</h4>
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">Data Completeness</span>
                <span className="text-sm font-medium text-green-600">99.2%</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">Reading Accuracy</span>
                <span className="text-sm font-medium text-green-600">99.8%</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-600">Timestamp Sync</span>
                <span className="text-sm font-medium text-yellow-600">97.5%</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}