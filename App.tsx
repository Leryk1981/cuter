import React, { useState, useCallback } from 'react';
import { DndContext, DragEndEvent, DragOverlay, PointerSensor, useSensor, useSensors } from '@dnd-kit/core';
import { arrayMove } from '@dnd-kit/sortable';

import type { Layout, Part, Settings, Sheet } from './types';
import { Header } from './components/Header';
import { SettingsPanel } from './components/SettingsPanel';
import { LogPanel } from './components/LogPanel';
import { InfoPanel } from './components/InfoPanel';
import { Sheet as SheetComponent } from './components/Sheet';
import { UnplacedPartsBin } from './components/UnplacedPartsBin';
import { useCuttingProcess } from './hooks/useCuttingProcess';

const App: React.FC = () => {
  const [settings, setSettings] = useState<Settings>({ margin: 6, kerf: 4 });
  const [layout, setLayout] = useState<Layout | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  
  // State for file inputs
  const [detailsFile, setDetailsFile] = useState<File | null>(null);
  const [materialsFile, setMaterialsFile] = useState<File | null>(null);

  const addLog = useCallback((message: string) => {
    setLogs(prev => [...prev, `${new Date().toLocaleTimeString()}: ${message}`]);
  }, []);

  const { run, isRunning } = useCuttingProcess({ addLog });

  const handleRun = async () => {
    if (!detailsFile || !materialsFile) {
      addLog("Error: Please select both details and materials files.");
      return;
    }
    const result = await run(settings, detailsFile, materialsFile);
    if (result) {
      setLayout(result);
    }
  };

  const handleReset = () => {
    setLayout(null);
    setLogs([]);
    setDetailsFile(null);
    setMaterialsFile(null);
    addLog("Layout and files have been reset.");
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Header />
      <main className="flex-grow p-4 grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* Left Column */}
        <div className="lg:col-span-1 flex flex-col gap-4">
          <SettingsPanel
            settings={settings}
            setSettings={setSettings}
            onRun={handleRun}
            onReset={handleReset}
            isRunning={isRunning}
            hasLayout={!!layout}
            detailsFile={detailsFile}
            setDetailsFile={setDetailsFile}
            materialsFile={materialsFile}
            setMaterialsFile={setMaterialsFile}
          />
          <LogPanel logs={logs} onClear={() => setLogs([])} />
        </div>

        {/* Right Column */}
        <div className="lg:col-span-3 flex flex-col gap-4 min-h-0">
          {!layout ? (
            <InfoPanel isRunning={isRunning} />
          ) : (
            <>
              <div className="flex-1 overflow-y-auto pr-2">
                <div className="flex flex-col items-center gap-10 pb-8">
                  {layout.sheets.map(sheet => (
                    <SheetComponent key={sheet.id} sheet={sheet} settings={settings} />
                  ))}
                </div>
              </div>
              <UnplacedPartsBin parts={layout.unplacedParts} settings={settings} />
            </>
          )}
        </div>
      </main>
    </div>
  );
};

export default App;
