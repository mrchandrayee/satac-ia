"use client";

import React from 'react';

interface ModernCardProps {
  children: React.ReactNode;
  variant?: 'glass' | 'neon' | 'gradient';
  className?: string;
  hover?: boolean;
}

export const ModernCard: React.FC<ModernCardProps> = ({
  children,
  variant = 'glass',
  className = '',
  hover = true,
}) => {
  const baseClass = 'rounded-xl p-6 transition-all duration-300';
  
  const variantClasses = {
    glass: 'theme-card-glass',
    neon: 'theme-card-neon',
    gradient: 'bg-gradient-neon',
  };

  return (
    <div className={`${baseClass} ${variantClasses[variant]} ${hover ? 'cursor-pointer' : ''} ${className}`}>
      {children}
    </div>
  );
};

interface ModernButtonProps {
  children: React.ReactNode;
  variant?: 'primary' | 'secondary' | 'outline';
  className?: string;
  onClick?: () => void;
  type?: 'button' | 'submit' | 'reset';
  disabled?: boolean;
}

export const ModernButton: React.FC<ModernButtonProps> = ({
  children,
  variant = 'primary',
  className = '',
  onClick,
  type = 'button',
  disabled = false,
}) => {
  const variantClasses = {
    primary: 'theme-btn-primary',
    secondary: 'theme-btn-secondary',
    outline: 'bg-transparent border-2 border-theme-neon-pink text-white hover:bg-theme-neon-pink/10',
  };

  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`${variantClasses[variant]} ${disabled ? 'opacity-50 cursor-not-allowed' : ''} ${className}`}
    >
      {children}
    </button>
  );
};

interface ModernBadgeProps {
  children: React.ReactNode;
  variant?: 'default' | 'purple' | 'cyan' | 'green';
  className?: string;
}

export const ModernBadge: React.FC<ModernBadgeProps> = ({
  children,
  variant = 'default',
  className = '',
}) => {
  const variantClasses = {
    default: 'theme-badge',
    purple: 'theme-badge bg-gradient-purple',
    cyan: 'theme-badge bg-gradient-cyan',
    green: 'bg-theme-accent-green text-white px-3 py-1 rounded-full text-xs font-bold uppercase',
  };

  return (
    <span className={`${variantClasses[variant]} ${className}`}>
      {children}
    </span>
  );
};

interface ModernInputProps {
  type?: string;
  placeholder?: string;
  value?: string;
  onChange?: (e: React.ChangeEvent<HTMLInputElement>) => void;
  className?: string;
  disabled?: boolean;
  required?: boolean;
}

export const ModernInput: React.FC<ModernInputProps> = ({
  type = 'text',
  placeholder,
  value,
  onChange,
  className = '',
  disabled = false,
  required = false,
}) => {
  return (
    <input
      type={type}
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      disabled={disabled}
      required={required}
      className={`theme-input ${className}`}
    />
  );
};

interface PricingCardProps {
  title: string;
  price: string;
  originalPrice: string;
  badge?: string;
  badgeVariant?: 'default' | 'purple' | 'cyan';
  features: string[];
  popular?: boolean;
  onSelect?: () => void;
}

export const PricingCard: React.FC<PricingCardProps> = ({
  title,
  price,
  originalPrice,
  badge,
  badgeVariant = 'default',
  features,
  popular = false,
  onSelect,
}) => {
  return (
    <div className={`theme-pricing-card ${popular ? 'theme-glow-pink' : ''}`}>
      <div className="flex justify-between items-start mb-4">
        <div>
          {badge && <ModernBadge variant={badgeVariant}>{badge}</ModernBadge>}
          <h3 className="text-2xl font-bold text-white mt-3">{title}</h3>
        </div>
      </div>
      
      <div className="mb-6">
        <div className="flex items-baseline gap-2">
          <span className="text-sm text-gray-400 line-through">{originalPrice}</span>
          <span className="text-5xl font-bold text-white">{price}</span>
        </div>
        <p className="text-gray-400 mt-1">Per Month</p>
      </div>

      <ul className="space-y-3 mb-8">
        {features.map((feature, index) => (
          <li key={index} className="flex items-center gap-2 text-gray-300">
            <span className="text-theme-accent-green">✓</span> {feature}
          </li>
        ))}
      </ul>

      <ModernButton variant="primary" className="w-full" onClick={onSelect}>
        Choose Plan
      </ModernButton>
    </div>
  );
};

interface IconCardProps {
  icon: string;
  title: string;
  description: string;
  gradient?: string;
}

export const IconCard: React.FC<IconCardProps> = ({
  icon,
  title,
  description,
  gradient = 'linear-gradient(135deg, #a855f7 0%, #d946ef 100%)',
}) => {
  return (
    <div className="theme-icon-card" style={{ background: gradient }}>
      <div className="w-16 h-16 bg-white/10 rounded-2xl flex items-center justify-center mb-4">
        <span className="text-4xl">{icon}</span>
      </div>
      <h3 className="text-2xl font-bold text-white mb-2">{title}</h3>
      <p className="text-gray-100 text-center">{description}</p>
    </div>
  );
};

interface TestimonialCardProps {
  quote: string;
  name: string;
  role: string;
  avatarGradient?: string;
}

export const TestimonialCard: React.FC<TestimonialCardProps> = ({
  quote,
  name,
  role,
  avatarGradient = 'linear-gradient(135deg, #d946ef 0%, #ff2d95 50%, #fb923c 100%)',
}) => {
  return (
    <div className="theme-testimonial">
      <p className="text-gray-300 mb-4">{quote}</p>
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full" style={{ background: avatarGradient }}></div>
        <div>
          <p className="font-bold text-white">{name}</p>
          <p className="text-sm text-gray-400">{role}</p>
        </div>
      </div>
    </div>
  );
};
