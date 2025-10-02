import React from 'react';
import { useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import type { Part as PartType, PlacedPart, Settings } from '../types';
import { BevelLines } from './BevelLines';

interface PartProps {
  part: PartType | PlacedPart;
  scale: number;
  settings: Settings;
  isPlaced: boolean;
}

export const Part: React.FC<PartProps> = ({ part, scale, settings, isPlaced }) => {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: part.id });

  const isRotated = isPlaced && 'is_rotated' in part && part.is_rotated;
  
  const displayWidth = isRotated ? part.dimensions.height : part.dimensions.width;
  const displayHeight = isRotated ? part.dimensions.width : part.dimensions.height;

  const style: React.CSSProperties = {
    width: displayWidth * scale,
    height: displayHeight * scale,
    opacity: isDragging ? 0.5 : 1,
    zIndex: isDragging ? 100 : 10,
    cursor: 'grab',
    ...(isPlaced && 'position' in part ? {
        position: 'absolute',
        left: part.position.x * scale,
        top: part.position.y * scale,
    } : {}),
    transform: CSS.Transform.toString(transform),
    transition,
  };
  
  const cutLineOffset = (settings.kerf / 2) * scale;
  
  // Text size calculation
  const smallestDim = Math.min(displayWidth, displayHeight) * scale;
  const fontSize = Math.max(Math.min(smallestDim / 4, 10), 6);
  const textIsVertical = displayHeight > displayWidth && displayHeight * scale > 40;

  const text = `${part.id.split('-')[1]} ${part.order_id} ${part.dimensions.width}x${part.dimensions.height}`;

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      className="bg-white rounded-sm flex items-center justify-center relative group border border-black/40"
      title={text}
    >
      {/* Cut Line */}
      <div 
        className="absolute border border-green-500"
        style={{
            left: -cutLineOffset,
            top: -cutLineOffset,
            right: -cutLineOffset,
            bottom: -cutLineOffset,
        }}
      />
      
      {/* Part Outline (Inner border) */}
      <div className="absolute inset-0 border border-black/30" />

      {/* Bevel Lines */}
      {part.bevel_type && part.bevel_type.toLowerCase() !== 'нет' && (
        <BevelLines 
            width={displayWidth}
            height={displayHeight}
            part={part}
            scale={scale}
            isRotated={isRotated}
        />
      )}

      {/* Text Label */}
      <div 
        className="text-black text-center leading-tight break-all overflow-hidden"
        style={{ 
            fontSize: `${fontSize}px`,
            transform: textIsVertical ? 'rotate(90deg)' : 'none',
            // Adjust width for rotated text to prevent overflow
            width: textIsVertical ? `${displayHeight * scale}px` : 'auto',
            height: textIsVertical ? `${displayWidth * scale}px` : 'auto',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
        }}
      >
          <span>{text}</span>
      </div>
    </div>
  );
};
