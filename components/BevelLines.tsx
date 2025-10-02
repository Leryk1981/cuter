import React from 'react';
// Fix: Import the 'Part' type to resolve the "Cannot find name 'Part'" error.
import type { Part, PlacedPart } from '../types';

interface BevelLinesProps {
    width: number;
    height: number;
    part: PlacedPart | Part;
    scale: number;
    isRotated: boolean;
}

// This component renders the bevel lines as SVG within a part
export const BevelLines: React.FC<BevelLinesProps> = ({ width, height, part, scale, isRotated }) => {
    const { f_long, f_short, bevel_offset_mm } = part;
    const offset = bevel_offset_mm * scale;
    
    // If no bevels, render nothing
    if (f_long === 0 && f_short === 0) return null;

    const svgWidth = width * scale + offset * 2;
    const svgHeight = height * scale + offset * 2;
    
    const lines = [];

    const fLong = isRotated ? f_short : f_long;
    const fShort = isRotated ? f_long : f_short;
    
    // Top line (f_long >= 2)
    if (fLong >= 2) {
        lines.push({ x1: 0, y1: -offset, x2: width * scale, y2: -offset });
    }
    // Bottom line (f_long >= 1)
    if (fLong >= 1) {
        lines.push({ x1: 0, y1: height * scale + offset, x2: width * scale, y2: height * scale + offset });
    }
    // Left line (f_short >= 1)
    if (fShort >= 1) {
        lines.push({ x1: -offset, y1: 0, x2: -offset, y2: height * scale });
    }
    // Right line (f_short >= 2)
    if (fShort >= 2) {
        lines.push({ x1: width * scale + offset, y1: 0, x2: width * scale + offset, y2: height * scale });
    }

    return (
        <svg
            className="absolute"
            style={{
                left: -offset,
                top: -offset,
                width: svgWidth,
                height: svgHeight,
                overflow: 'visible',
            }}
        >
            {lines.map((line, index) => (
                <line
                    key={index}
                    x1={line.x1 + offset}
                    y1={line.y1 + offset}
                    x2={line.x2 + offset}
                    y2={line.y2 + offset}
                    stroke="cyan"
                    strokeWidth="1.5"
                    strokeDasharray="4 2"
                />
            ))}
        </svg>
    );
};
