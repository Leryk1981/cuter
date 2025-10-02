import React, { useState } from 'react';
import {
  DndContext,
  DragEndEvent,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core';
import {
  SortableContext,
  rectSortingStrategy,
} from '@dnd-kit/sortable';
import type { Layout, Part, PlacedPart, Sheet as SheetType, Settings } from '../types';
import { Sheet } from './Sheet';
import { UnplacedPartsBin } from './UnplacedPartsBin';

interface CuttingLayoutViewerProps {
  initialLayout: Layout;
  settings: Settings;
}

export const CuttingLayoutViewer: React.FC<CuttingLayoutViewerProps> = ({ initialLayout, settings }) => {
  const [sheets, setSheets] = useState<SheetType[]>(initialLayout.sheets);
  const [unplacedParts, setUnplacedParts] = useState<Part[]>(initialLayout.unplacedParts);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    })
  );

  const findContainer = (id: string) => {
    if (id === 'unplaced-bin') {
      return { container: { id: 'unplaced-bin' }, items: unplacedParts };
    }
    const sheet = sheets.find(s => s.id === id);
    if (sheet) {
        return { container: sheet, items: sheet.parts };
    }
    return null;
  };
  
  const findPartAndContainer = (partId: string) => {
    const unplacedPart = unplacedParts.find(p => p.id === partId)
    if (unplacedPart) {
        return { part: unplacedPart, containerId: 'unplaced-bin' };
    }
    for (const sheet of sheets) {
        const part = sheet.parts.find(p => p.id === partId);
        if (part) {
            return { part, containerId: sheet.id };
        }
    }
    return { part: undefined, containerId: null };
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;

    if (!over || active.id === over.id) {
      return;
    }
    
    const { part: activePart, containerId: sourceContainerId } = findPartAndContainer(active.id as string);
    if (!activePart || !sourceContainerId) return;

    // Find the destination container by checking if `over.id` is a sheet or the bin.
    let destContainerId = over.id as string;
    let destIsSheet = sheets.some(s => s.id === destContainerId);
    let destIsBin = destContainerId === 'unplaced-bin';
    
    // If `over.id` is a part, find its parent container.
    if (!destIsSheet && !destIsBin) {
      const { containerId } = findPartAndContainer(over.id as string);
      if (!containerId) return; // Dropped on a part whose container can't be found
      destContainerId = containerId;
    }
    
    if (sourceContainerId === destContainerId) return;

    // --- State update logic ---

    // 1. Remove from source
    if (sourceContainerId === 'unplaced-bin') {
        setUnplacedParts(prev => prev.filter(p => p.id !== active.id));
    } else {
        setSheets(prev => prev.map(s => 
            s.id === sourceContainerId ? { ...s, parts: s.parts.filter(p => p.id !== active.id) } : s
        ));
    }

    // 2. Add to destination
    if (destContainerId === 'unplaced-bin') {
        const { position, is_rotated, ...partToMove } = activePart as PlacedPart; // Strip placed-specific properties
        setUnplacedParts(prev => [...prev, partToMove]);
    } else {
        const partToMove: PlacedPart = { 
          ...activePart, 
          position: { x: settings.margin, y: settings.margin }, // Reset position to top-left corner
          // Fix: Cast activePart to PlacedPart within the type guard to resolve the 'unknown' type error.
          is_rotated: 'is_rotated' in activePart ? (activePart as PlacedPart).is_rotated : false,
        };
        setSheets(prev => prev.map(s => 
            s.id === destContainerId ? { ...s, parts: [...s.parts, partToMove] } : s
        ));
    }
  };


  const allPartIds = [
    ...sheets.flatMap(s => s.parts.map(p => p.id)),
    ...unplacedParts.map(p => p.id)
  ];

  return (
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
        <div className="flex flex-col h-full">
            <UnplacedPartsBin parts={unplacedParts} settings={settings} />
            <div className="flex-grow overflow-auto p-1 mt-4">
                <h3 className="text-xl font-semibold mb-2 ml-2">Cutting Layouts</h3>
                <div className="grid grid-cols-1 xl:grid-cols-2 2xl:grid-cols-3 gap-4">
                    <SortableContext items={allPartIds} strategy={rectSortingStrategy}>
                        {sheets.map(sheet => (
                            <Sheet key={sheet.id} sheet={sheet} settings={settings} />
                        ))}
                    </SortableContext>
                </div>
            </div>
        </div>
    </DndContext>
  );
};
