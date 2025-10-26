"use client";

import { useEffect, useState, useRef } from "react";
import { 
  SignalIcon, 
  ExclamationTriangleIcon,
  CheckCircleIcon,
  XCircleIcon,
  ClockIcon
} from "@heroicons/react/24/outline";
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

interface NetworkTopologyProps {
  meters: Meter[];
  alerts: Alert[];
  onNodeClick: (node: NetworkNode) => void;
}

export default function NetworkTopology({ meters, alerts, onNodeClick }: NetworkTopologyProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [nodes, setNodes] = useState<NetworkNode[]>([]);
  const [selectedNode, setSelectedNode] = useState<NetworkNode | null>(null);
  const [viewBox, setViewBox] = useState({ x: 0, y: 0, width: 800, height: 600 });

  useEffect(() => {
    // Generate network topology from meters data
    const networkNodes: NetworkNode[] = [];
    
    // Add substations (mock data for visualization)
    networkNodes.push({
      id: 'substation-1',
      type: 'substation',
      x: 400,
      y: 50,
      status: 'online',
      data: { name: 'Main Substation', voltage: '33kV', capacity: '50MVA' },
      connections: ['transformer-1', 'transformer-2', 'transformer-3']
    });

    // Add transformers
    const transformers = [
      { id: 'transformer-1', x: 200, y: 150, zone: 'Zone A' },
      { id: 'transformer-2', x: 400, y: 150, zone: 'Zone B' },
      { id: 'transformer-3', x: 600, y: 150, zone: 'Zone C' }
    ];

    transformers.forEach(transformer => {
      networkNodes.push({
        id: transformer.id,
        type: 'transformer',
        x: transformer.x,
        y: transformer.y,
        status: 'online',
        data: { name: transformer.zone, voltage: '11kV', capacity: '5MVA' },
        connections: []
      });
    });

    // Add gateways and meters based on actual meter data
    meters.slice(0, 20).forEach((meter, index) => {
      const transformerIndex = index % 3;
      const transformer = transformers[transformerIndex];
      const angle = (index * 30) * (Math.PI / 180);
      const radius = 100 + (index % 5) * 20;
      
      // Add gateway for every 5 meters
      if (index % 5 === 0) {
        const gatewayX = transformer.x + Math.cos(angle) * (radius - 50);
        const gatewayY = transformer.y + Math.sin(angle) * (radius - 50) + 100;
        
        networkNodes.push({
          id: `gateway-${Math.floor(index / 5)}`,
          type: 'gateway',
          x: gatewayX,
          y: gatewayY,
          status: 'online',
          data: { name: `Gateway ${Math.floor(index / 5) + 1}`, type: meter.communication_type },
          connections: [transformer.id]
        });
      }

      const meterX = transformer.x + Math.cos(angle) * radius;
      const meterY = transformer.y + Math.sin(angle) * radius + 100;

      networkNodes.push({
        id: meter.meter_id,
        type: 'meter',
        x: meterX,
        y: meterY,
        status: meter.status as 'online' | 'offline' | 'maintenance' | 'error',
        data: meter,
        connections: [`gateway-${Math.floor(index / 5)}`]
      });
    });

    setNodes(networkNodes);
  }, [meters]);

  const getNodeColor = (node: NetworkNode) => {
    const hasAlert = alerts.some(alert => alert.meter_id === node.id);
    
    if (hasAlert) return '#ef4444'; // red for alerts
    
    switch (node.status) {
      case 'online': return '#10b981'; // green
      case 'offline': return '#6b7280'; // gray
      case 'maintenance': return '#f59e0b'; // yellow
      case 'error': return '#ef4444'; // red
      default: return '#6b7280';
    }
  };

  const getNodeIcon = (node: NetworkNode) => {
    switch (node.type) {
      case 'substation': return '⚡';
      case 'transformer': return '🔌';
      case 'gateway': return '📡';
      case 'meter': return '📊';
      default: return '●';
    }
  };

  const handleNodeClick = (node: NetworkNode) => {
    setSelectedNode(node);
    onNodeClick(node);
  };

  const renderConnections = () => {
    return nodes.map(node => 
      node.connections.map(connectionId => {
        const connectedNode = nodes.find(n => n.id === connectionId);
        if (!connectedNode) return null;

        return (
          <line
            key={`${node.id}-${connectionId}`}
            x1={node.x}
            y1={node.y}
            x2={connectedNode.x}
            y2={connectedNode.y}
            stroke="#e5e7eb"
            strokeWidth="2"
            opacity="0.6"
          />
        );
      })
    ).flat().filter(Boolean);
  };

  const renderNodes = () => {
    return nodes.map(node => (
      <g key={node.id}>
        <circle
          cx={node.x}
          cy={node.y}
          r={node.type === 'substation' ? 20 : node.type === 'transformer' ? 15 : node.type === 'gateway' ? 12 : 8}
          fill={getNodeColor(node)}
          stroke="#ffffff"
          strokeWidth="2"
          className="cursor-pointer hover:opacity-80 transition-opacity"
          onClick={() => handleNodeClick(node)}
        />
        <text
          x={node.x}
          y={node.y + 5}
          textAnchor="middle"
          className="text-xs font-bold fill-white pointer-events-none"
        >
          {getNodeIcon(node)}
        </text>
        <text
          x={node.x}
          y={node.y + 35}
          textAnchor="middle"
          className="text-xs fill-gray-600 pointer-events-none"
        >
          {node.type === 'meter' ? node.data.serial_number?.slice(-4) : node.data.name}
        </text>
      </g>
    ));
  };

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-900">Network Topology</h3>
        <div className="flex items-center space-x-4 text-sm">
          <div className="flex items-center">
            <div className="w-3 h-3 bg-green-500 rounded-full mr-2"></div>
            <span>Online</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-gray-500 rounded-full mr-2"></div>
            <span>Offline</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-yellow-500 rounded-full mr-2"></div>
            <span>Maintenance</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-red-500 rounded-full mr-2"></div>
            <span>Alert</span>
          </div>
        </div>
      </div>

      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.width} ${viewBox.height}`}
          className="w-full h-96 border border-gray-200 rounded"
          style={{ minHeight: '400px' }}
        >
          {renderConnections()}
          {renderNodes()}
        </svg>

        {selectedNode && (
          <div className="absolute top-4 right-4 bg-white border border-gray-200 rounded-lg p-4 shadow-lg max-w-xs">
            <div className="flex items-center justify-between mb-2">
              <h4 className="font-semibold text-gray-900">
                {selectedNode.type === 'meter' ? selectedNode.data.serial_number : selectedNode.data.name}
              </h4>
              <button
                onClick={() => setSelectedNode(null)}
                className="text-gray-400 hover:text-gray-600"
              >
                ×
              </button>
            </div>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">Type:</span>
                <span className="capitalize">{selectedNode.type}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">Status:</span>
                <span className={`capitalize ${
                  selectedNode.status === 'online' ? 'text-green-600' :
                  selectedNode.status === 'offline' ? 'text-gray-600' :
                  selectedNode.status === 'maintenance' ? 'text-yellow-600' :
                  'text-red-600'
                }`}>
                  {selectedNode.status}
                </span>
              </div>
              {selectedNode.type === 'meter' && (
                <>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Location:</span>
                    <span>{selectedNode.data.zone || 'N/A'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Communication:</span>
                    <span>{selectedNode.data.communication_type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Last Reading:</span>
                    <span>{new Date(selectedNode.data.last_reading_time).toLocaleTimeString()}</span>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}