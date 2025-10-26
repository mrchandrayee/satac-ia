"use client";

import { useState, useEffect } from 'react';
import { Alert, AlertEvidence } from '@/types';
import { apiClient } from '@/lib/api';
import { format } from 'date-fns';
import { MapPinIcon, UserIcon, ClockIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline';

interface AlertDetailProps {
  alert: Alert;
  onClose: () => void;
  onUpdate: () => void;
}

export default function AlertDetail({ alert, onClose, onUpdate }: AlertDetailProps) {
  const [evidence, setEvidence] = useState<AlertEvidence[]>([]);
  const [loadingEvidence, setLoadingEvidence] = useState(false);
  const [activeTab, setActiveTab] = useState<'details' | 'evidence' | 'actions'>('details');

  useEffect(() => {
    if (activeTab === 'evidence') {
      fetchEvidence();
    }
  }, [activeTab, alert.alert_id]);

  const fetchEvidence = async () => {
    try {
      setLoadingEvidence(true);
      const response = await apiClient.getAlertEvidence(alert.alert_id);
      if (response.data) {
        setEvidence(response.data as AlertEvidence[]);
      }
    } catch (error) {
      console.error('Failed to fetch evidence:', error);
    } finally {
      setLoadingEvidence(false);
    }
  };

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'text-red-600 bg-red-100';
      case 'high': return 'text-orange-600 bg-orange-100';
      case 'medium': return 'text-yellow-600 bg-yellow-100';
      case 'low': return 'text-green-600 bg-green-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'open': return 'text-blue-600 bg-blue-100';
      case 'acknowledged': return 'text-purple-600 bg-purple-100';
      case 'investigating': return 'text-yellow-600 bg-yellow-100';
      case 'resolved': return 'text-green-600 bg-green-100';
      case 'closed': return 'text-gray-600 bg-gray-100';
      default: return 'text-gray-600 bg-gray-100';
    }
  };

  return (
    <div className="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50">
      <div className="relative top-20 mx-auto p-5 border w-11/12 max-w-4xl shadow-lg rounded-md bg-white">
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-medium text-gray-900">Alert Details</h3>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600"
          >
            <span className="sr-only">Close</span>
            <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Alert Header */}
        <div className="bg-gray-50 p-4 rounded-lg mb-6">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <h4 className="text-xl font-semibold text-gray-900">{alert.title}</h4>
              <p className="text-gray-600 mt-1">{alert.description}</p>
            </div>
            <div className="flex space-x-2">
              <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getSeverityColor(alert.severity)}`}>
                {alert.severity.toUpperCase()}
              </span>
              <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(alert.status)}`}>
                {alert.status.toUpperCase()}
              </span>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <span className="text-gray-500">Type:</span>
              <p className="font-medium">{alert.alert_type.replace('_', ' ')}</p>
            </div>
            <div>
              <span className="text-gray-500">Priority:</span>
              <p className="font-medium">{alert.priority_score}</p>
            </div>
            <div>
              <span className="text-gray-500">Occurrences:</span>
              <p className="font-medium">{alert.occurrence_count}</p>
            </div>
            <div>
              <span className="text-gray-500">Evidence:</span>
              <p className="font-medium">{alert.evidence_count}</p>
            </div>
          </div>
        </div>

        {/* Tabs */}
        <div className="border-b border-gray-200 mb-6">
          <nav className="-mb-px flex space-x-8">
            {[
              { id: 'details', name: 'Details', current: activeTab === 'details' },
              { id: 'evidence', name: 'Evidence', current: activeTab === 'evidence' },
              { id: 'actions', name: 'Actions', current: activeTab === 'actions' },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as 'details' | 'evidence' | 'actions')}
                className={`py-2 px-1 border-b-2 font-medium text-sm ${
                  tab.current
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                }`}
              >
                {tab.name}
              </button>
            ))}
          </nav>
        </div>

        {/* Tab Content */}
        {activeTab === 'details' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <h5 className="text-sm font-medium text-gray-900 mb-3">Basic Information</h5>
                <dl className="space-y-2">
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">Alert ID:</dt>
                    <dd className="text-sm text-gray-900">{alert.alert_id}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">Source System:</dt>
                    <dd className="text-sm text-gray-900">{alert.source_system}</dd>
                  </div>
                  {alert.meter_id && (
                    <div className="flex justify-between">
                      <dt className="text-sm text-gray-500">Meter ID:</dt>
                      <dd className="text-sm text-gray-900">{alert.meter_id}</dd>
                    </div>
                  )}
                  {alert.customer_id && (
                    <div className="flex justify-between">
                      <dt className="text-sm text-gray-500">Customer ID:</dt>
                      <dd className="text-sm text-gray-900">{alert.customer_id}</dd>
                    </div>
                  )}
                  {alert.confidence_score && (
                    <div className="flex justify-between">
                      <dt className="text-sm text-gray-500">Confidence:</dt>
                      <dd className="text-sm text-gray-900">{alert.confidence_score}%</dd>
                    </div>
                  )}
                </dl>
              </div>

              <div>
                <h5 className="text-sm font-medium text-gray-900 mb-3">Timestamps</h5>
                <dl className="space-y-2">
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">Detected:</dt>
                    <dd className="text-sm text-gray-900">{format(new Date(alert.detected_at), 'MMM dd, yyyy HH:mm')}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">First Occurrence:</dt>
                    <dd className="text-sm text-gray-900">{format(new Date(alert.first_occurrence), 'MMM dd, yyyy HH:mm')}</dd>
                  </div>
                  {alert.last_occurrence && (
                    <div className="flex justify-between">
                      <dt className="text-sm text-gray-500">Last Occurrence:</dt>
                      <dd className="text-sm text-gray-900">{format(new Date(alert.last_occurrence), 'MMM dd, yyyy HH:mm')}</dd>
                    </div>
                  )}
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">Created:</dt>
                    <dd className="text-sm text-gray-900">{format(new Date(alert.created_at), 'MMM dd, yyyy HH:mm')}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-500">Updated:</dt>
                    <dd className="text-sm text-gray-900">{format(new Date(alert.updated_at), 'MMM dd, yyyy HH:mm')}</dd>
                  </div>
                </dl>
              </div>
            </div>

            {/* Assignment Information */}
            {(alert.assigned_to || alert.acknowledged_by || alert.resolved_by) && (
              <div>
                <h5 className="text-sm font-medium text-gray-900 mb-3">Assignment & Resolution</h5>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {alert.assigned_to && (
                    <div className="bg-blue-50 p-3 rounded-lg">
                      <div className="flex items-center">
                        <UserIcon className="h-5 w-5 text-blue-600 mr-2" />
                        <div>
                          <p className="text-sm font-medium text-blue-900">Assigned to</p>
                          <p className="text-sm text-blue-700">{alert.assigned_to}</p>
                          {alert.assigned_at && (
                            <p className="text-xs text-blue-600">
                              {format(new Date(alert.assigned_at), 'MMM dd, HH:mm')}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {alert.acknowledged_by && (
                    <div className="bg-purple-50 p-3 rounded-lg">
                      <div className="flex items-center">
                        <ClockIcon className="h-5 w-5 text-purple-600 mr-2" />
                        <div>
                          <p className="text-sm font-medium text-purple-900">Acknowledged by</p>
                          <p className="text-sm text-purple-700">{alert.acknowledged_by}</p>
                          {alert.acknowledged_at && (
                            <p className="text-xs text-purple-600">
                              {format(new Date(alert.acknowledged_at), 'MMM dd, HH:mm')}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {alert.resolved_by && (
                    <div className="bg-green-50 p-3 rounded-lg">
                      <div className="flex items-center">
                        <ExclamationTriangleIcon className="h-5 w-5 text-green-600 mr-2" />
                        <div>
                          <p className="text-sm font-medium text-green-900">Resolved by</p>
                          <p className="text-sm text-green-700">{alert.resolved_by}</p>
                          {alert.resolved_at && (
                            <p className="text-xs text-green-600">
                              {format(new Date(alert.resolved_at), 'MMM dd, HH:mm')}
                            </p>
                          )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Location Information */}
            {(alert.latitude || alert.longitude || alert.location_description) && (
              <div>
                <h5 className="text-sm font-medium text-gray-900 mb-3">Location</h5>
                <div className="bg-gray-50 p-4 rounded-lg">
                  <div className="flex items-start">
                    <MapPinIcon className="h-5 w-5 text-gray-600 mr-3 mt-0.5" />
                    <div>
                      {alert.location_description && (
                        <p className="text-sm text-gray-900">{alert.location_description}</p>
                      )}
                      {(alert.latitude && alert.longitude) && (
                        <p className="text-sm text-gray-600">
                          Coordinates: {alert.latitude.toFixed(6)}, {alert.longitude.toFixed(6)}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Additional Details */}
            {alert.details && Object.keys(alert.details).length > 0 && (
              <div>
                <h5 className="text-sm font-medium text-gray-900 mb-3">Additional Details</h5>
                <pre className="bg-gray-50 p-4 rounded-lg text-sm overflow-x-auto">
                  {JSON.stringify(alert.details, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}

        {activeTab === 'evidence' && (
          <div>
            {loadingEvidence ? (
              <div className="flex justify-center items-center h-32">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
              </div>
            ) : evidence.length > 0 ? (
              <div className="space-y-4">
                {evidence.map((item) => (
                  <div key={item.id} className="border border-gray-200 rounded-lg p-4">
                    <div className="flex justify-between items-start mb-3">
                      <h6 className="text-sm font-medium text-gray-900">{item.evidence_type}</h6>
                      {item.is_verified && (
                        <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                          Verified
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-gray-600 mb-3">{item.evidence_description}</p>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs text-gray-500">
                      {item.fraud_type && (
                        <div>
                          <span className="font-medium">Type:</span> {item.fraud_type.replace('_', ' ')}
                        </div>
                      )}
                      {item.fraud_confidence && (
                        <div>
                          <span className="font-medium">Confidence:</span> {item.fraud_confidence}%
                        </div>
                      )}
                      {item.estimated_loss_kwh && (
                        <div>
                          <span className="font-medium">Est. Loss:</span> {item.estimated_loss_kwh} kWh
                        </div>
                      )}
                      <div>
                        <span className="font-medium">Created:</span> {format(new Date(item.created_at), 'MMM dd, yyyy')}
                      </div>
                    </div>

                    {item.verified_by && (
                      <div className="mt-3 text-xs text-gray-500">
                        Verified by {item.verified_by} on {format(new Date(item.verified_at!), 'MMM dd, yyyy HH:mm')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-8">
                <p className="text-gray-500">No evidence available for this alert</p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'actions' && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <button
                onClick={() => {/* TODO: Implement acknowledge */}}
                className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
                disabled={alert.status !== 'open'}
              >
                Acknowledge Alert
              </button>

              <button
                onClick={() => {/* TODO: Implement assign */}}
                className="px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700"
              >
                Assign to User
              </button>

              <button
                onClick={() => {/* TODO: Implement investigate */}}
                className="px-4 py-2 bg-yellow-600 text-white rounded-md hover:bg-yellow-700"
                disabled={alert.status === 'resolved' || alert.status === 'closed'}
              >
                Start Investigation
              </button>

              <button
                onClick={() => {/* TODO: Implement resolve */}}
                className="px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
                disabled={alert.status === 'resolved' || alert.status === 'closed'}
              >
                Resolve Alert
              </button>
            </div>

            <div className="border-t pt-4">
              <button
                onClick={() => {/* TODO: Implement add evidence */}}
                className="px-4 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700"
              >
                Add Evidence
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}