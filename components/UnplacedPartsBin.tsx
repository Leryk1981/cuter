import React from 'react';
import { useDroppable } from '@dnd-kit/core';
import { SortableContext, horizontalListSortingStrategy } from '@dnd-kit/sortable';
import type { Part as PartType, Settings } from '../types';
import { Part } from './Part';

interface UnplacedPartsBinProps {
  parts: PartType[];
  settings: Settings;
}

export const UnplacedPartsBin: React.FC<UnplacedPartsBinProps> = ({ parts, settings }) => {
  const { setNodeRef, isOver } = useDroppable({
    id: 'unplaced-bin',
  });

  return (
    <div className="bg-white dark:bg-gray-800 p-4 rounded-lg shadow-md">
      <h3 className="text-xl font-semibold mb-2">Unplaced Parts ({parts.length})</h3>
      <div
        ref={setNodeRef}
        className={`flex items-center gap-2 p-2 min-h-[80px] rounded-md bg-gray-100 dark:bg-gray-900/50 border-2 ${isOver ? 'border-red-500' : 'border-dashed border-gray-400 dark:border-gray-600'} transition-colors overflow-x-auto`}
      >
        <SortableContext items={parts.map(p => p.id)} strategy={horizontalListSortingStrategy}>
            {parts.length > 0 ? (
                parts.map(part => (
                    <Part key={part.id} part={part} scale={0.25} settings={settings} isPlaced={false} />
                ))
            ) : (
                <p className="text-gray-500 dark:text-gray-400 text-center w-full">All parts have been placed.</p>
            )}
        </SortableContext>
      </div>
    </div>
  );
};
