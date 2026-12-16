import { createContext, useContext, useState, useEffect } from 'react';
import { getUserPreferences, saveUserPreferences } from '../utils/formatters';

const PreferencesContext = createContext();

export const usePreferences = () => {
  const context = useContext(PreferencesContext);
  if (!context) {
    throw new Error('usePreferences must be used within a PreferencesProvider');
  }
  return context;
};

export const PreferencesProvider = ({ children }) => {
  const [preferences, setPreferences] = useState(getUserPreferences());

  // Load preferences on mount
  useEffect(() => {
    const stored = getUserPreferences();
    setPreferences(stored);
    
    // Listen for preference changes from other tabs/instances
    const handleStorageChange = () => {
      setPreferences(getUserPreferences());
    };
    
    window.addEventListener('preferencesChanged', handleStorageChange);
    
    return () => {
      window.removeEventListener('preferencesChanged', handleStorageChange);
    };
  }, []);

  // Update preferences and persist
  const updatePreferences = (newPreferences) => {
    const updated = { ...preferences, ...newPreferences };
    setPreferences(updated);
    saveUserPreferences(updated);
  };

  const value = {
    preferences,
    updatePreferences,
  };

  return (
    <PreferencesContext.Provider value={value}>
      {children}
    </PreferencesContext.Provider>
  );
};

