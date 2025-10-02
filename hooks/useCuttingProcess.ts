import { useState, useCallback } from 'react';
import type { Layout, Settings } from '../types';
import { generateLayout } from '../services/packingService';

interface UseCuttingProcessProps {
  addLog: (message: string) => void;
}

export const useCuttingProcess = ({ addLog }: UseCuttingProcessProps) => {
  const [isRunning, setIsRunning] = useState(false);

  const run = useCallback(async (settings: Settings, detailsFile: File, materialsFile: File): Promise<Layout | null> => {
    setIsRunning(true);
    addLog('Starting cutting process with Python backend...');
    addLog('Sending data to the server for processing.');
    addLog(`Settings: Margin=${settings.margin}mm, Kerf=${settings.kerf}mm`);
    
    try {
      const result = await generateLayout(settings, detailsFile, materialsFile, addLog);
      
      const placedCount = result.sheets.reduce((acc, sheet) => acc + sheet.parts.length, 0);
      addLog(`Backend processing complete. Placed ${placedCount} parts across ${result.sheets.length} sheets/remnants.`);
      
      if (result.unplacedParts.length > 0) {
        addLog(`Warning: ${result.unplacedParts.length} parts could not be placed.`);
      }

      setIsRunning(false);
      return result;

    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'An unknown error occurred';
      addLog(`Error during backend processing: ${errorMessage}`);
      console.error(error);
      setIsRunning(false);
      return null;
    }
  }, [addLog]);

  return { run, isRunning };
};
