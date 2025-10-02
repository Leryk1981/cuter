
import React from 'react';

interface InfoPanelProps {
    isRunning: boolean;
}

const LoadingSpinner: React.FC = () => (
    <div className="flex flex-col items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
        <p className="mt-4 text-lg">Generating Layout...</p>
    </div>
);

export const InfoPanel: React.FC<InfoPanelProps> = ({ isRunning }) => {
    return (
        <div className="w-full h-full bg-white dark:bg-gray-800 rounded-lg shadow-md flex items-center justify-center p-8 text-center">
            {isRunning ? <LoadingSpinner /> : (
                 <div className="text-gray-500 dark:text-gray-400">
                    <svg xmlns="http://www.w3.org/2000/svg" className="mx-auto h-16 w-16" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                    </svg>
                    <h2 className="mt-4 text-2xl font-bold">Ready to Optimize</h2>
                    <p className="mt-2 max-w-md mx-auto">
                        Configure your settings in the panel on the left and click "Run Cutting Process" to generate and view the interactive cutting layouts.
                    </p>
                </div>
            )}
        </div>
    );
};
