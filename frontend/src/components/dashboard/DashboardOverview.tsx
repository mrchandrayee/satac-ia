"use client";

import { 
  BoltIcon, 
  ExclamationTriangleIcon,
  ShieldExclamationIcon,
  WrenchScrewdriverIcon,
  ChartBarIcon,
  SignalIcon
} from "@heroicons/react/24/outline";

interface DashboardData {
  networkStatus: {
    totalMeters: number;
    onlineMeters: number;
    offlineMeters: number;
    networkCoverage: number;
  };
  consumption: {
    totalConsumption: number;
    peakDemand: number;
    averageLoad: number;
    loadFactor: number;
  };
  alerts: {
    totalAlerts: number;
    criticalAlerts: number;
    warningAlerts: number;
    infoAlerts: number;
  };
  fraud: {
    suspiciousActivities: number;
    confirmedFraud: number;
    investigationsPending: number;
    recoveredAmount: number;
  };
  maintenance: {
    scheduledMaintenance: number;
    urgentRepairs: number;
    equipmentHealth: number;
    predictedFailures: number;
  };
}

interface DashboardOverviewProps {
  data: DashboardData | null;
}

export default function DashboardOverview({ data }: DashboardOverviewProps) {
  if (!data) {
    return <div>No data available</div>;
  }

  const metrics = [
    {
      title: "Network Status",
      icon: SignalIcon,
      items: [
        { label: "Total Meters", value: data.networkStatus.totalMeters.toLocaleString(), change: "+2.3%" },
        { label: "Online Meters", value: data.networkStatus.onlineMeters.toLocaleString(), change: "+0.8%" },
        { label: "Network Coverage", value: `${data.networkStatus.networkCoverage}%`, change: "+0.2%" },
      ]
    },
    {
      title: "Power Consumption",
      icon: BoltIcon,
      items: [
        { label: "Total Consumption", value: `${data.consumption.totalConsumption} MWh`, change: "+5.2%" },
        { label: "Peak Demand", value: `${data.consumption.peakDemand} MW`, change: "+3.1%" },
        { label: "Load Factor", value: `${(data.consumption.loadFactor * 100).toFixed(1)}%`, change: "+1.5%" },
      ]
    },
    {
      title: "System Alerts",
      icon: ExclamationTriangleIcon,
      items: [
        { label: "Total Alerts", value: data.alerts.totalAlerts.toString(), change: "-12%" },
        { label: "Critical", value: data.alerts.criticalAlerts.toString(), change: "-25%" },
        { label: "Warnings", value: data.alerts.warningAlerts.toString(), change: "-8%" },
      ]
    },
    {
      title: "Fraud Detection",
      icon: ShieldExclamationIcon,
      items: [
        { label: "Suspicious Activities", value: data.fraud.suspiciousActivities.toString(), change: "+15%" },
        { label: "Confirmed Fraud", value: data.fraud.confirmedFraud.toString(), change: "-20%" },
        { label: "Recovered Amount", value: `$${data.fraud.recoveredAmount.toLocaleString()}`, change: "+45%" },
      ]
    },
    {
      title: "Maintenance",
      icon: WrenchScrewdriverIcon,
      items: [
        { label: "Scheduled Tasks", value: data.maintenance.scheduledMaintenance.toString(), change: "+8%" },
        { label: "Urgent Repairs", value: data.maintenance.urgentRepairs.toString(), change: "-30%" },
        { label: "Equipment Health", value: `${data.maintenance.equipmentHealth}%`, change: "+2.1%" },
      ]
    },
    {
      title: "Analytics",
      icon: ChartBarIcon,
      items: [
        { label: "Offline Meters", value: data.networkStatus.offlineMeters.toString(), change: "-15%" },
        { label: "Predicted Failures", value: data.maintenance.predictedFailures.toString(), change: "-40%" },
        { label: "Investigations", value: data.fraud.investigationsPending.toString(), change: "+25%" },
      ]
    },
  ];

  return (
    <div className="space-y-6">
      {/* Key Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {metrics.map((section, index) => (
          <div key={index} className="card">
            <div className="flex items-center mb-4">
              <section.icon className="h-6 w-6 text-blue-600 mr-2" />
              <h3 className="text-lg font-semibold text-gray-900">{section.title}</h3>
            </div>
            <div className="space-y-3">
              {section.items.map((item, itemIndex) => (
                <div key={itemIndex} className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">{item.label}</span>
                  <div className="text-right">
                    <div className="font-semibold text-gray-900">{item.value}</div>
                    <div className={`text-xs ${
                      item.change.startsWith('+') ? 'text-green-600' : 
                      item.change.startsWith('-') ? 'text-red-600' : 'text-gray-500'
                    }`}>
                      {item.change}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Quick Actions */}
      <div className="card">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Quick Actions</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <button className="btn-primary text-center">
            View Network Map
          </button>
          <button className="btn-secondary text-center">
            Generate Report
          </button>
          <button className="btn-secondary text-center">
            Schedule Maintenance
          </button>
          <button className="btn-secondary text-center">
            Export Data
          </button>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="card">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Recent Activity</h3>
        <div className="space-y-3">
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <div className="flex items-center">
              <div className="h-2 w-2 bg-red-500 rounded-full mr-3"></div>
              <span className="text-sm">Critical alert: Power outage in Zone 7</span>
            </div>
            <span className="text-xs text-gray-500">5 min ago</span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <div className="flex items-center">
              <div className="h-2 w-2 bg-yellow-500 rounded-full mr-3"></div>
              <span className="text-sm">Fraud detection: Suspicious meter reading pattern</span>
            </div>
            <span className="text-xs text-gray-500">12 min ago</span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <div className="flex items-center">
              <div className="h-2 w-2 bg-green-500 rounded-full mr-3"></div>
              <span className="text-sm">Maintenance completed: Transformer T-456</span>
            </div>
            <span className="text-xs text-gray-500">1 hour ago</span>
          </div>
          <div className="flex items-center justify-between py-2">
            <div className="flex items-center">
              <div className="h-2 w-2 bg-blue-500 rounded-full mr-3"></div>
              <span className="text-sm">New customer registration: 150 meters added</span>
            </div>
            <span className="text-xs text-gray-500">2 hours ago</span>
          </div>
        </div>
      </div>
    </div>
  );
}