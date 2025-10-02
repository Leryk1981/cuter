import React from 'react';
import type { Settings } from '../types';

interface SettingsPanelProps {
  settings: Settings;
  setSettings: React.Dispatch<React.SetStateAction<Settings>>;
  onRun: () => void;
  onReset: () => void;
  isRunning: boolean;
  hasLayout: boolean;
  detailsFile: File | null;
  setDetailsFile: (file: File | null) => void;
  materialsFile: File | null;
  setMaterialsFile: (file: File | null) => void;
}

const FileInput: React.FC<{ label: string; id: string; file: File | null; onChange: (file: File | null) => void; disabled: boolean; }> = ({ label, id, file, onChange, disabled }) => (
  <div>
    <label htmlFor={id} className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
      {label}
    </label>
    <div className="flex items-center">
      <input
        type="file"
        id={id}
        accept=".csv"
        onChange={(e) => onChange(e.target.files ? e.target.files[0] : null)}
        className="block w-full text-sm text-gray-500 dark:text-gray-400
          file:mr-4 file:py-2 file:px-4
          file:rounded-md file:border-0
          file:text-sm file:font-semibold
          file:bg-blue-50 dark:file:bg-blue-900/50 file:text-blue-700 dark:file:text-blue-300
          hover:file:bg-blue-100 dark:hover:file:bg-blue-900/70
          disabled:opacity-50 disabled:cursor-not-allowed"
        disabled={disabled}
      />
    </div>
    {file && <p className="text-xs text-gray-500 dark:text-gray-400 mt-1 truncate">Selected: {file.name}</p>}
  </div>
);

const NumberInput: React.FC<{ label: string, value: number, onChange: (val: number) => void }> = ({ label, value, onChange }) => (
  <div>
    <label className="block text-sm font-medium text-gray-700 dark:text-gray-300">
      {label} (mm)
    </label>
    <input
      type="number"
      value={value}
      onChange={(e) => onChange(parseInt(e.target.value, 10) || 0)}
      className="mt-1 block w-full rounded-md border-gray-300 dark:border-gray-600 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm bg-white dark:bg-gray-700"
    />
  </div>
);

export const SettingsPanel: React.FC<SettingsPanelProps> = ({ 
  settings, setSettings, onRun, onReset, isRunning, hasLayout,
  detailsFile, setDetailsFile, materialsFile, setMaterialsFile
}) => {
  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-lg shadow-md flex flex-col gap-6">
      <h2 className="text-lg font-bold border-b border-gray-200 dark:border-gray-700 pb-2">Configuration</h2>
      
      <div className="space-y-4">
        <FileInput 
          label="Details File (CSV)" 
          id="details-file" 
          file={detailsFile} 
          onChange={setDetailsFile}
          disabled={isRunning || hasLayout} />
        <FileInput 
          label="Materials File (CSV)" 
          id="materials-file" 
          file={materialsFile}
          onChange={setMaterialsFile}
          disabled={isRunning || hasLayout} />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <NumberInput 
          label="Margin"
          value={settings.margin}
          onChange={(val) => setSettings(s => ({...s, margin: val}))}
        />
        <NumberInput 
          label="Kerf"
          value={settings.kerf}
          onChange={(val) => setSettings(s => ({...s, kerf: val}))}
        />
      </div>

      <div className="flex flex-col space-y-2">
        <button
          onClick={onRun}
          disabled={isRunning}
          className="w-full bg-blue-600 text-white font-bold py-2 px-4 rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:bg-gray-400 dark:disabled:bg-gray-600 disabled:cursor-not-allowed transition-colors"
        >
          {isRunning ? 'Processing...' : 'Run Cutting Process'}
        </button>
        <button
          onClick={onReset}
          disabled={!hasLayout || isRunning}
          className="w-full bg-gray-500 text-white font-bold py-2 px-4 rounded-md hover:bg-gray-600 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-400 disabled:bg-gray-300 dark:disabled:bg-gray-700 disabled:cursor-not-allowed transition-colors"
        >
          Reset Layout
        </button>
      </div>
    </div>
  );
};
