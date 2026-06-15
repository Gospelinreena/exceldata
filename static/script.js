// Load tables when database selection changes
document.getElementById('viewDatabase').addEventListener('change', loadTables);

// Load tables on page load
loadTables();

// Upload form handler
document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const file = document.getElementById('fileInput').files[0];
    const tableName = document.getElementById('tableName').value;
    
    // Get selected databases
    const selectedDbs = [];
    document.querySelectorAll('.db-selector input:checked').forEach(cb => {
        selectedDbs.push(cb.value);
    });
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('table_name', tableName);
    formData.append('databases', selectedDbs.join(','));
    
    const resultDiv = document.getElementById('uploadResult');
    resultDiv.innerHTML = '<p>Uploading...</p>';
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        
        if (data.success) {
            resultDiv.innerHTML = `
                <div style="background:#d4edda;padding:10px;border-radius:4px;">
                    <strong>Success!</strong><br>
                    Table: ${data.table_name}<br>
                    Rows: ${data.rows}<br>
                    Columns: ${data.columns}<br>
                    PostgreSQL: ${data.postgresql || 'Not selected'}<br>
                    MySQL: ${data.mysql || 'Not selected'}<br>
                    MongoDB: ${data.mongodb || 'Not selected'}
                </div>
            `;
            loadTables(); // Refresh table list
        } else {
            resultDiv.innerHTML = `<div style="background:#f8d7da;padding:10px;border-radius:4px;">Error: ${data.error}</div>`;
        }
    } catch (error) {
        resultDiv.innerHTML = `<div style="background:#f8d7da;padding:10px;border-radius:4px;">Error: ${error.message}</div>`;
    }
});

// Load tables for selected database
async function loadTables() {
    const database = document.getElementById('viewDatabase').value;
    const tableSelect = document.getElementById('viewTable');
    tableSelect.innerHTML = '<option>Loading...</option>';
    
    try {
        const response = await fetch(`/tables?database=${database}`);
        const data = await response.json();
        
        tableSelect.innerHTML = '<option value="">Select table</option>';
        if (data.tables) {
            data.tables.forEach(table => {
                tableSelect.innerHTML += `<option value="${table}">${table}</option>`;
            });
        }
    } catch (error) {
        tableSelect.innerHTML = '<option>Error loading tables</option>';
    }
}

// Load table data
async function loadTableData() {
    const database = document.getElementById('viewDatabase').value;
    const tableName = document.getElementById('viewTable').value;
    
    if (!tableName) return;
    
    const dataDiv = document.getElementById('dataView');
    dataDiv.innerHTML = '<p>Loading data...</p>';
    
    try {
        const response = await fetch(`/tables/${tableName}/data?database=${database}&limit=50`);
        const data = await response.json();
        
        if (data.data && data.data.length > 0) {
            const columns = Object.keys(data.data[0]);
            
            let html = '<table><thead><tr>';
            columns.forEach(col => {
                html += `<th>${col}</th>`;
            });
            html += '</tr></thead><tbody>';
            
            data.data.forEach(row => {
                html += '<tr>';
                columns.forEach(col => {
                    html += `<td>${row[col] !== null ? row[col] : ''}</td>`;
                });
                html += '</tr>';
            });
            html += '</tbody></table>';
            html += `<p>Showing ${data.data.length} rows</p>`;
            
            dataDiv.innerHTML = html;
        } else {
            dataDiv.innerHTML = '<p>No data found</p>';
        }
    } catch (error) {
        dataDiv.innerHTML = `<p>Error: ${error.message}</p>`;
    }
}