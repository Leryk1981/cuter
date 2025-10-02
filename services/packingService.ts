import type { Layout, Settings } from '../types';


export const generateLayout = async (settings: Settings, detailsFile: File, materialsFile: File, addLog: (message: string) => void): Promise<Layout> => {
    addLog('Sending request to Python backend...');
    addLog(`Uploading ${detailsFile.name} and ${materialsFile.name}...`);
    
    try {
        const formData = new FormData();
        formData.append('details_file', detailsFile);
        formData.append('materials_file', materialsFile);
        formData.append('settings', JSON.stringify(settings));

        const response = await fetch('http://localhost:5000/api/pack', {
            method: 'POST',
            // 'Content-Type' header is not needed; the browser will set it
            // to 'multipart/form-data' with the correct boundary.
            body: formData,
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(`HTTP error! status: ${response.status} - ${errorData.error || 'Unknown error'}`);
        }

        const layout = await response.json() as Layout;
        addLog('Received response from backend.');

        // Post-process positions to add the margin for rendering
        layout.sheets.forEach(sheet => {
            sheet.parts.forEach(part => {
                part.position.x += settings.margin;
                part.position.y += settings.margin;
            });
        });
        return layout;
    } catch (e) {
        const errorMessage = e instanceof Error ? e.message : String(e);
        addLog(`Error fetching layout from backend: ${errorMessage}`);
        console.error("Error calling packing API:", e);
        throw new Error("Failed to get layout from the backend.");
    }
};