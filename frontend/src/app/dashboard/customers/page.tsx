"use client";

import { useState } from 'react';
import CustomerList from '@/components/customers/CustomerList';
import CustomerForm from '@/components/customers/CustomerForm';
import CustomerSearch from '@/components/customers/CustomerSearch';
import CustomerPreferences from '@/components/customers/CustomerPreferences';
import CustomerMeterAssignment from '@/components/customers/CustomerMeterAssignment';
import type { Customer } from '@/types';

type ViewMode = 'list' | 'create' | 'edit' | 'view' | 'search' | 'preferences' | 'meters';

export default function CustomersPage() {
  const [viewMode, setViewMode] = useState<ViewMode>('list');
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null);

  const handleCustomerSelect = (customer: Customer) => {
    setSelectedCustomer(customer);
    setViewMode('view');
  };

  const handleCustomerEdit = (customer: Customer) => {
    setSelectedCustomer(customer);
    setViewMode('edit');
  };

  const handleCustomerDelete = async (customer: Customer) => {
    if (confirm(`Are you sure you want to deactivate customer ${customer.first_name} ${customer.last_name}?`)) {
      // The delete functionality would be handled in the CustomerList component
      // For now, we'll just show the confirmation
      alert('Customer deactivation would be implemented here');
    }
  };

  const handleSuccess = () => {
    setViewMode('list');
    setSelectedCustomer(null);
  };

  const handleCancel = () => {
    setViewMode('list');
    setSelectedCustomer(null);
  };

  const renderContent = () => {
    switch (viewMode) {
      case 'create':
        return (
          <CustomerForm
            onSuccess={handleSuccess}
            onCancel={handleCancel}
          />
        );

      case 'edit':
        return selectedCustomer ? (
          <CustomerForm
            customer={selectedCustomer}
            onSuccess={handleSuccess}
            onCancel={handleCancel}
          />
        ) : null;

      case 'view':
        return selectedCustomer ? (
          <CustomerDetailView
            customer={selectedCustomer}
            onEdit={() => setViewMode('edit')}
            onBack={handleCancel}
            onManagePreferences={() => setViewMode('preferences')}
            onManageMeters={() => setViewMode('meters')}
          />
        ) : null;

      case 'search':
        return (
          <CustomerSearch
            onCustomerSelect={handleCustomerSelect}
          />
        );

      case 'preferences':
        return selectedCustomer ? (
          <div>
            <div className="mb-4">
              <button
                onClick={() => setViewMode('view')}
                className="text-blue-600 hover:text-blue-800 flex items-center"
              >
                ← Back to Customer Details
              </button>
            </div>
            <CustomerPreferences
              customerId={selectedCustomer.customer_id}
              onSuccess={() => setViewMode('view')}
              onCancel={() => setViewMode('view')}
            />
          </div>
        ) : null;

      case 'meters':
        return selectedCustomer ? (
          <div>
            <div className="mb-4">
              <button
                onClick={() => setViewMode('view')}
                className="text-blue-600 hover:text-blue-800 flex items-center"
              >
                ← Back to Customer Details
              </button>
            </div>
            <CustomerMeterAssignment
              customerId={selectedCustomer.customer_id}
              onSuccess={() => setViewMode('view')}
            />
          </div>
        ) : null;

      default:
        return (
          <CustomerList
            onCustomerSelect={handleCustomerSelect}
            onCustomerEdit={handleCustomerEdit}
            onCustomerDelete={handleCustomerDelete}
          />
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Customer Management</h1>
          <p className="text-gray-600">Manage customer profiles, preferences, and meter assignments</p>
        </div>

        {/* Action Buttons */}
        <div className="flex space-x-3">
          {viewMode === 'list' && (
            <>
              <button
                onClick={() => setViewMode('search')}
                className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                Search Customers
              </button>
              <button
                onClick={() => setViewMode('create')}
                className="px-4 py-2 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                Create Customer
              </button>
            </>
          )}
          {viewMode !== 'list' && viewMode !== 'search' && (
            <button
              onClick={handleCancel}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              Back to List
            </button>
          )}
        </div>
      </div>

      {/* Content */}
      {renderContent()}
    </div>
  );
}

function CustomerDetailView({
  customer,
  onEdit,
  onBack,
  onManagePreferences,
  onManageMeters
}: {
  customer: Customer;
  onEdit: () => void;
  onBack: () => void;
  onManagePreferences: () => void;
  onManageMeters: () => void;
}) {
  return (
    <div className="space-y-6">
      {/* Customer Header */}
      <div className="bg-white p-6 rounded-lg shadow-sm border">
        <div className="flex justify-between items-start">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">
              {customer.first_name} {customer.last_name}
            </h2>
            <p className="text-gray-600">Customer ID: {customer.customer_id}</p>
            <p className="text-gray-600">Account: {customer.account_number}</p>
          </div>
          <div className="flex space-x-3">
            <button
              onClick={onManagePreferences}
              className="px-4 py-2 text-sm font-medium text-blue-600 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100"
            >
              Manage Preferences
            </button>
            <button
              onClick={onManageMeters}
              className="px-4 py-2 text-sm font-medium text-green-600 bg-green-50 border border-green-200 rounded-md hover:bg-green-100"
            >
              Manage Meters
            </button>
            <button
              onClick={onEdit}
              className="px-4 py-2 text-sm font-medium text-indigo-600 bg-indigo-50 border border-indigo-200 rounded-md hover:bg-indigo-100"
            >
              Edit Customer
            </button>
          </div>
        </div>
      </div>

      {/* Customer Details */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Basic Information */}
        <div className="bg-white p-6 rounded-lg shadow-sm border">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Basic Information</h3>
          <dl className="space-y-3">
            <div>
              <dt className="text-sm font-medium text-gray-500">Full Name</dt>
              <dd className="text-sm text-gray-900">{customer.first_name} {customer.last_name}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Account Number</dt>
              <dd className="text-sm text-gray-900">{customer.account_number}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Customer Type</dt>
              <dd className="text-sm text-gray-900 capitalize">{customer.customer_type}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Connection Type</dt>
              <dd className="text-sm text-gray-900 capitalize">{customer.connection_type.replace('_', ' ')}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Tariff Category</dt>
              <dd className="text-sm text-gray-900">{customer.tariff_category}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Status</dt>
              <dd className="text-sm">
                <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                  customer.is_active
                    ? 'bg-green-100 text-green-800'
                    : 'bg-red-100 text-red-800'
                }`}>
                  {customer.is_active ? 'Active' : 'Inactive'}
                </span>
              </dd>
            </div>
          </dl>
        </div>

        {/* Contact Information */}
        <div className="bg-white p-6 rounded-lg shadow-sm border">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Contact Information</h3>
          <dl className="space-y-3">
            <div>
              <dt className="text-sm font-medium text-gray-500">Phone</dt>
              <dd className="text-sm text-gray-900">{customer.phone_number || 'Not provided'}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Email</dt>
              <dd className="text-sm text-gray-900">{customer.email || 'Not provided'}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Address</dt>
              <dd className="text-sm text-gray-900">
                {customer.address_line1}
                {customer.address_line2 && <br />}
                {customer.address_line2}
                <br />
                {customer.city}, {customer.region}
                {customer.postal_code && ` ${customer.postal_code}`}
              </dd>
            </div>
            {customer.latitude && customer.longitude && (
              <div>
                <dt className="text-sm font-medium text-gray-500">Coordinates</dt>
                <dd className="text-sm text-gray-900">
                  {customer.latitude.toFixed(6)}, {customer.longitude.toFixed(6)}
                </dd>
              </div>
            )}
          </dl>
        </div>

        {/* Account Information */}
        <div className="bg-white p-6 rounded-lg shadow-sm border">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Account Information</h3>
          <dl className="space-y-3">
            <div>
              <dt className="text-sm font-medium text-gray-500">Registration Date</dt>
              <dd className="text-sm text-gray-900">{new Date(customer.registration_date).toLocaleDateString()}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Last Updated</dt>
              <dd className="text-sm text-gray-900">{new Date(customer.last_updated).toLocaleDateString()}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Meter Count</dt>
              <dd className="text-sm text-gray-900">{customer.meter_count}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Behavior Segment</dt>
              <dd className="text-sm text-gray-900 capitalize">{customer.behavior_segment.replace('_', ' ')}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Avg Monthly Consumption</dt>
              <dd className="text-sm text-gray-900">{customer.avg_monthly_consumption} kWh</dd>
            </div>
          </dl>
        </div>

        {/* Billing Information */}
        <div className="bg-white p-6 rounded-lg shadow-sm border">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Billing Information</h3>
          <dl className="space-y-3">
            <div>
              <dt className="text-sm font-medium text-gray-500">Billing Cycle</dt>
              <dd className="text-sm text-gray-900 capitalize">{customer.billing_cycle || 'Not set'}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Payment Method</dt>
              <dd className="text-sm text-gray-900">{customer.payment_method || 'Not set'}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-gray-500">Credit Limit</dt>
              <dd className="text-sm text-gray-900">{customer.credit_limit ? `$${customer.credit_limit}` : 'Not set'}</dd>
            </div>
            {customer.national_id && (
              <div>
                <dt className="text-sm font-medium text-gray-500">National ID</dt>
                <dd className="text-sm text-gray-900">{customer.national_id}</dd>
              </div>
            )}
          </dl>
        </div>
      </div>
    </div>
  );
}