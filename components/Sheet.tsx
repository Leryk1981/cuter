import React, { useMemo } from 'react';
import { useDroppable } from '@dnd-kit/core';
import { SortableContext, rectSortingStrategy } from '@dnd-kit/sortable';
import type { Sheet as SheetType, Settings } from '../types';
import { Part } from './Part';

interface SheetProps {
  sheet: SheetType;
  settings: Settings;
}

export const Sheet: React.FC<SheetProps> = ({ sheet, settings }) => {
  const { setNodeRef, isOver } = useDroppable({ id: sheet.id });
  const scale = useMemo(() => {
    const CM_TO_PX = 37.7952755906;
    const TARGET_WIDTH_CM = 14;
    const STANDARD_SHEET_WIDTH_MM = 2800;
    return (CM_TO_PX * TARGET_WIDTH_CM) / STANDARD_SHEET_WIDTH_MM;
  }, []);

  const sheetPixelWidth = sheet.dimensions.width * scale;
  const sheetPixelHeight = sheet.dimensions.height * scale;

  const sortedParts = useMemo(() => 
    [...sheet.parts].sort((a, b) => parseInt(a.id.split('-')[1]) - parseInt(b.id.split('-')[1])),
  [sheet.parts]);


  return (
    <div
      className="bg-white dark:bg-gray-800 p-6 rounded-lg shadow-xl flex flex-col items-center"
      style={{ width: sheetPixelWidth + 64 }}
    >
        <div className="flex-shrink-0">
            <h4 className="font-bold text-lg truncate" title={sheet.filename}>{sheet.filename}</h4>
            <p className="text-sm text-gray-500 dark:text-gray-400 mb-2">
                Sheet ID: {sheet.original_id} ({sheet.dimensions.width}mm x {sheet.dimensions.height}mm)
            </p>
        </div>
        
      <div
        ref={setNodeRef}
        style={{
          width: sheetPixelWidth,
          height: sheetPixelHeight,
        }}
        className="relative bg-gray-200 dark:bg-gray-700 rounded-sm border border-black/50"
      >
        {/* Work Area Outline */}
        <div 
            className={`absolute border-2 ${isOver ? 'border-blue-500' : 'border-dashed border-gray-400 dark:border-gray-600'} transition-colors`}
            style={{
                left: settings.margin * scale,
                top: settings.margin * scale,
                width: (sheet.dimensions.width - 2 * settings.margin) * scale,
                height: (sheet.dimensions.height - 2 * settings.margin) * scale,
            }}
        />

        <SortableContext items={sheet.parts.map(p => p.id)} strategy={rectSortingStrategy}>
          {sheet.parts.map(part => (
            <Part key={part.id} part={part} scale={scale} settings={settings} isPlaced={true} />
          ))}
        </SortableContext>
      </div>

      {/* Details List */}
      <div className="mt-4 pt-2 border-t border-gray-200 dark:border-gray-700">
        <h5 className="font-semibold text-sm">Parts List</h5>
        <div className="text-xs font-mono text-gray-600 dark:text-gray-400 max-h-24 overflow-y-auto pr-2">
            {sortedParts.map(p => (
                <p key={p.id} className="truncate">
                    part_{p.id.split('-').slice(0,2).join('_')}_{p.dimensions.width}x{p.dimensions.height}
                </p>
            ))}
        </div>
      </div>
    </div>
  );
};
