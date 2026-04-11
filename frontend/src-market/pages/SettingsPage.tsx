import { motion } from 'framer-motion';
import { useEffect, useState, type ChangeEvent, type Dispatch, type SetStateAction } from 'react';
import { useAuth } from '@/context/AuthContext';

type SettingsPageProps = {
  onClose: () => void;
};

type SettingsTab = 'account' | 'device';
type DeviceMode = 'low' | 'balanced' | 'high';

type AccountTabProps = {
  profilePhoto: string | null;
  setProfilePhoto: Dispatch<SetStateAction<string | null>>;
};

type DeviceTabProps = {
  deviceMode: DeviceMode;
  setDeviceMode: Dispatch<SetStateAction<DeviceMode>>;
};

const AccountTab = ({ profilePhoto, setProfilePhoto }: AccountTabProps) => {
  const { user } = useAuth();
  const [displayName, setDisplayName] = useState(localStorage.getItem('solarDisplayName') || '');
  const [editingName, setEditingName] = useState(false);

  const handlePhotoChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setProfilePhoto(url);
    localStorage.setItem('solarProfilePhoto', url);
  };

  return (
    <div>
      <div style={{ marginBottom: '2rem', textAlign: 'center' }}>
        <div
          style={{
            width: '80px',
            height: '80px',
            borderRadius: '50%',
            border: '2px solid rgba(255,255,255,0.12)',
            background: profilePhoto ? `url(${profilePhoto}) center/cover` : 'rgba(255,255,255,0.06)',
            margin: '0 auto 0.75rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '2rem',
            cursor: 'pointer',
            overflow: 'hidden',
          }}
        >
          {!profilePhoto && '👤'}
        </div>
        <div
          style={{
            fontFamily: 'JetBrains Mono',
            fontSize: '0.6rem',
            letterSpacing: '0.2em',
            color: 'rgba(255,255,255,0.3)',
            marginBottom: '0.5rem',
          }}
        >
          PROFILE PHOTO
        </div>
        <label
          style={{
            fontFamily: 'JetBrains Mono',
            fontSize: '0.65rem',
            color: 'rgba(255,255,255,0.45)',
            border: '1px solid rgba(255,255,255,0.1)',
            borderRadius: '6px',
            padding: '0.3rem 0.8rem',
            cursor: 'pointer',
          }}
        >
          CHANGE PHOTO
          <input type="file" accept="image/*" onChange={handlePhotoChange} style={{ display: 'none' }} />
        </label>
      </div>

      {!editingName ? (
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '0.85rem 0',
            borderBottom: '1px solid rgba(255,255,255,0.05)',
          }}
        >
          <span
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.62rem',
              letterSpacing: '0.2em',
              color: 'rgba(255,255,255,0.3)',
              textTransform: 'uppercase',
            }}
          >
            DISPLAY NAME
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span
              style={{
                fontFamily: 'JetBrains Mono',
                fontSize: '0.75rem',
                color: displayName ? 'rgba(255,255,255,0.8)' : 'rgba(255,255,255,0.25)',
              }}
            >
              {displayName || 'Not set'}
            </span>
            <button
              onClick={() => setEditingName(true)}
              style={{
                fontFamily: 'JetBrains Mono',
                fontSize: '0.6rem',
                color: 'rgba(255,229,0,0.7)',
                background: 'none',
                border: '1px solid rgba(255,229,0,0.2)',
                borderRadius: '4px',
                padding: '0.2rem 0.5rem',
                cursor: 'pointer',
              }}
            >
              EDIT
            </button>
          </div>
        </div>
      ) : (
        <div
          style={{
            display: 'flex',
            gap: '0.5rem',
            alignItems: 'center',
            padding: '0.85rem 0',
            borderBottom: '1px solid rgba(255,255,255,0.05)',
          }}
        >
          <input
            autoFocus
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                localStorage.setItem('solarDisplayName', displayName);
                setEditingName(false);
              }
              if (e.key === 'Escape') setEditingName(false);
            }}
            placeholder="Enter display name"
            style={{
              flex: 1,
              fontFamily: 'JetBrains Mono',
              fontSize: '0.75rem',
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(255,255,255,0.12)',
              borderRadius: '8px',
              padding: '0.5rem 0.75rem',
              color: '#FFFFFF',
              outline: 'none',
            }}
          />
          <button
            onClick={() => {
              localStorage.setItem('solarDisplayName', displayName);
              setEditingName(false);
            }}
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.6rem',
              color: '#000000',
              background: '#FFE500',
              border: 'none',
              borderRadius: '6px',
              padding: '0.4rem 0.8rem',
              cursor: 'pointer',
            }}
          >
            SAVE
          </button>
          <button
            onClick={() => setEditingName(false)}
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.6rem',
              color: 'rgba(255,255,255,0.4)',
              background: 'none',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '6px',
              padding: '0.4rem 0.8rem',
              cursor: 'pointer',
            }}
          >
            CANCEL
          </button>
        </div>
      )}

      {[
        { label: 'EMAIL', value: user?.email || 'Guest' },
        { label: 'STATUS', value: user ? 'AUTHENTICATED' : 'GUEST' },
        { label: 'SESSION', value: 'ACTIVE' },
      ].map((row) => (
        <div
          key={row.label}
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '0.85rem 0',
            borderBottom: '1px solid rgba(255,255,255,0.05)',
          }}
        >
          <span
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.62rem',
              letterSpacing: '0.2em',
              color: 'rgba(255,255,255,0.3)',
              textTransform: 'uppercase',
            }}
          >
            {row.label}
          </span>
          <span
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.75rem',
              color: 'rgba(255,255,255,0.8)',
            }}
          >
            {row.value}
          </span>
        </div>
      ))}
    </div>
  );
};

const DeviceTab = ({ deviceMode, setDeviceMode }: DeviceTabProps) => {
  const modes: Array<{
    id: DeviceMode;
    title: string;
    subtitle: string;
    specs: string;
    recommended: string;
    warningAgents: number | null;
    warningDays: number | null;
  }> = [
    {
      id: 'low',
      title: 'LOW',
      subtitle: 'Optimized for older hardware',
      specs: 'Max 100 agents · Max 17 days',
      recommended: 'Recommended for laptops with less than 8GB RAM',
      warningAgents: 100,
      warningDays: 17,
    },
    {
      id: 'balanced',
      title: 'BALANCED',
      subtitle: 'Best for most devices',
      specs: 'Max 200 agents · Max 29 days',
      recommended: 'Recommended for modern laptops',
      warningAgents: 200,
      warningDays: 29,
    },
    {
      id: 'high',
      title: 'HIGH',
      subtitle: 'Full simulation power',
      specs: 'Unlimited agents · Unlimited days',
      recommended: 'Recommended for desktop or M-series Mac',
      warningAgents: null,
      warningDays: null,
    },
  ];

  return (
    <div>
      <div
        style={{
          fontFamily: 'Bebas Neue',
          fontSize: '1.8rem',
          color: '#FFFFFF',
          marginBottom: '0.4rem',
          letterSpacing: '0.06em',
        }}
      >
        DEVICE OPTIMIZATION
      </div>
      <div
        style={{
          fontFamily: 'JetBrains Mono',
          fontSize: '0.72rem',
          color: 'rgba(255,255,255,0.3)',
          marginBottom: '1.75rem',
          lineHeight: 1.6,
        }}
      >
        Adjust simulation scale to match your hardware.
      </div>

      {modes.map((mode) => (
        <div
          key={mode.id}
          onClick={() => {
            setDeviceMode(mode.id);
            localStorage.setItem('solarDeviceMode', mode.id);
          }}
          style={{
            background:
              deviceMode === mode.id
                ? 'linear-gradient(145deg, #16140A, #0D0B05)'
                : 'linear-gradient(145deg, #111113, #0A0A0C)',
            border:
              deviceMode === mode.id
                ? '1px solid rgba(255,229,0,0.35)'
                : '1px solid rgba(255,255,255,0.07)',
            borderRadius: '14px',
            padding: '1.25rem 1.5rem',
            marginBottom: '0.75rem',
            cursor: 'pointer',
            transition: 'all 0.2s ease',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div>
              <div
                style={{
                  fontFamily: 'Bebas Neue',
                  fontSize: '1.3rem',
                  color: deviceMode === mode.id ? '#FFE500' : '#FFFFFF',
                  letterSpacing: '0.08em',
                  marginBottom: '0.2rem',
                }}
              >
                {mode.title}
              </div>
              <div
                style={{
                  fontFamily: 'JetBrains Mono',
                  fontSize: '0.68rem',
                  color: 'rgba(255,255,255,0.45)',
                  marginBottom: '0.3rem',
                }}
              >
                {mode.subtitle}
              </div>
              <div
                style={{
                  fontFamily: 'JetBrains Mono',
                  fontSize: '0.65rem',
                  color: 'rgba(255,255,255,0.25)',
                }}
              >
                {mode.specs}
              </div>
            </div>
            {deviceMode === mode.id && (
              <div
                style={{
                  width: '8px',
                  height: '8px',
                  borderRadius: '50%',
                  background: '#FFE500',
                  marginTop: '0.25rem',
                  boxShadow: '0 0 8px rgba(255,229,0,0.6)',
                }}
              />
            )}
          </div>
          <div
            style={{
              fontFamily: 'JetBrains Mono',
              fontSize: '0.6rem',
              color: 'rgba(255,255,255,0.2)',
              marginTop: '0.5rem',
            }}
          >
            {mode.recommended}
          </div>
        </div>
      ))}
    </div>
  );
};

export const SettingsPage = ({ onClose }: SettingsPageProps) => {
  const [activeTab, setActiveTab] = useState<SettingsTab>('account');
  const [deviceMode, setDeviceMode] = useState<DeviceMode>('balanced');
  const [profilePhoto, setProfilePhoto] = useState<string | null>(null);

  useEffect(() => {
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = '';
    };
  }, []);

  useEffect(() => {
    const savedPhoto = localStorage.getItem('solarProfilePhoto');
    const savedDeviceMode = localStorage.getItem('solarDeviceMode');
    if (savedPhoto) {
      setProfilePhoto(savedPhoto);
    }
    if (savedDeviceMode === 'low' || savedDeviceMode === 'balanced' || savedDeviceMode === 'high') {
      setDeviceMode(savedDeviceMode);
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  useEffect(() => {
    localStorage.setItem('solarDeviceMode', deviceMode);
  }, [deviceMode]);

  useEffect(() => {
    if (profilePhoto) {
      localStorage.setItem('solarProfilePhoto', profilePhoto);
      return;
    }
    localStorage.removeItem('solarProfilePhoto');
  }, [profilePhoto]);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={onClose}
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        zIndex: 9999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'rgba(0,0,0,0.85)',
        backdropFilter: 'blur(12px)',
      }}
    >
      <motion.div
        initial={{ opacity: 0, scale: 0.96, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.96 }}
        transition={{ type: 'spring', stiffness: 300, damping: 30 }}
        onClick={(e) => e.stopPropagation()}
        style={{
          position: 'relative',
          width: 'min(560px, 92vw)',
          height: 'min(700px, 88vh)',
          background: 'linear-gradient(145deg, #0D0D0F, #0A0A0C)',
          border: '1px solid rgba(255,255,255,0.08)',
          borderRadius: '24px',
          display: 'grid',
          gridTemplateColumns: '190px 1fr',
          overflow: 'hidden',
          boxShadow: '0 40px 120px rgba(0,0,0,0.9)',
        }}
      >
          <button
            onClick={onClose}
            style={{
              position: 'absolute',
              top: '1.25rem',
              right: '1.25rem',
              fontFamily: 'JetBrains Mono',
              fontSize: '0.7rem',
              color: 'rgba(255,255,255,0.35)',
              background: 'none',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '6px',
              padding: '0.3rem 0.6rem',
              cursor: 'pointer',
            }}
          >
            ESC
          </button>

          <div
            style={{
              background: 'rgba(255,255,255,0.02)',
              borderRight: '1px solid rgba(255,255,255,0.06)',
              padding: '2rem 1rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.5rem',
              height: '100%',
              overflowY: 'auto',
            }}
          >
            <div
              style={{
                fontFamily: 'WoodBlock, sans-serif',
                fontSize: '1.3rem',
                color: '#FFE500',
                marginBottom: '1.5rem',
                paddingLeft: '0.5rem',
              }}
            >
              SOLAR
            </div>

            {['account', 'device'].map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab as SettingsTab)}
                style={{
                  padding: '0.75rem 1rem',
                  borderRadius: '10px',
                  fontFamily: 'JetBrains Mono',
                  fontSize: '0.72rem',
                  letterSpacing: '0.2em',
                  textTransform: 'uppercase',
                  textAlign: 'left',
                  cursor: 'pointer',
                  border: 'none',
                  borderLeft: activeTab === tab ? '2px solid #FFE500' : '2px solid transparent',
                  background: activeTab === tab ? 'rgba(255,255,255,0.06)' : 'transparent',
                  color: activeTab === tab ? '#FFFFFF' : 'rgba(255,255,255,0.4)',
                }}
              >
                {tab === 'account' ? 'ACCOUNT' : 'DEVICE'}
              </button>
            ))}
          </div>

          <div style={{ padding: '2rem', overflowY: 'auto', height: '100%' }}>
            {activeTab === 'account' && (
              <AccountTab profilePhoto={profilePhoto} setProfilePhoto={setProfilePhoto} />
            )}
            {activeTab === 'device' && <DeviceTab deviceMode={deviceMode} setDeviceMode={setDeviceMode} />}
          </div>
      </motion.div>
    </motion.div>
  );
};