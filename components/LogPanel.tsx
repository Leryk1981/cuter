
import React, { useRef, useEffect } from 'react';

interface LogPanelProps {
  logs: string[];
  onClear: () => void;
}

export const LogPanel: React.FC<LogPanelProps> = ({ logs, onClear }) => {
  const logContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-lg shadow-md flex flex-col h-64 lg:flex-grow">
      <div className="flex justify-between items-center border-b border-gray-200 dark:border-gray-700 pb-2 mb-2">
        <h2 className="text-lg font-bold">Logs</h2>
        <button 
          onClick={onClear} 
          className="text-sm bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-200 py-1 px-3 rounded-md transition-colors"
        >
          Clear
        </button>
      </div>
      <div ref={logContainerRef} className="flex-grow overflow-y-auto text-sm font-mono space-y-1 pr-2">
        {logs.map((log, index) => (
          <p key={index} className="text-gray-600 dark:text-gray-300 break-words">{log}</p>
        ))}
      </div>
    </div>
  );
};
