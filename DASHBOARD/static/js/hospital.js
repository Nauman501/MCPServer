// Utility to update the split/actual display in the modal header
function updateSplitCountDisplay(splitted, actual) {
    const splitCountElem = document.getElementById('preview-split-count');
    const splitCountLabelElem = document.getElementById('preview-split-count-label');
    if (splitCountElem) {
        if (splitted !== null && splitted !== undefined && splitted !== '' && !isNaN(splitted)) {
            splitCountElem.textContent = `${splitted} / ${actual}`;
            if (splitCountLabelElem) splitCountLabelElem.textContent = 'Splitted/Actual';
            if (parseInt(splitted) === parseInt(actual)) {
                splitCountElem.style.color = '#28a745'; // green
            } else {
                splitCountElem.style.color = '#dc3545'; // red
            }
        } else {
            splitCountElem.textContent = `${actual}`;
            if (splitCountLabelElem) splitCountLabelElem.textContent = 'Actual Categories';
            splitCountElem.style.color = '#fff'; // white like the label
        }
    }
}
// Enhanced Medical Dashboard JavaScript
'use strict';

// Utility Functions
const Utils = {
    // Enhanced Toast notification with better styling
    showToast(message, type = 'danger', duration = 4000) {
        const toastContainer = document.querySelector('.toast-container') || this.createToastContainer();
        const toastId = 'toast-' + Date.now();

        const toast = document.createElement('div');
        toast.id = toastId;
        toast.className = `toast align-items-center text-bg-${type} border-0`;
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');

        const iconMap = {
            success: 'bi-check-circle-fill',
            danger: 'bi-exclamation-triangle-fill',
            warning: 'bi-exclamation-circle-fill',
            info: 'bi-info-circle-fill'
        };

        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body d-flex align-items-center">
                    <i class="bi ${iconMap[type] || iconMap.info} me-2"></i>
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        `;

        toastContainer.appendChild(toast);

        // Initialize Bootstrap toast
        const bsToast = new bootstrap.Toast(toast, {
            autohide: true,
            delay: duration
        });

        bsToast.show();

        // Clean up after toast is hidden
        toast.addEventListener('hidden.bs.toast', () => {
            toast.remove();
        });

        return bsToast;
    },

    createToastContainer() {
        const container = document.createElement('div');
        container.className = 'toast-container position-fixed top-0 end-0 p-3';
        container.style.zIndex = '1055';
        document.body.appendChild(container);
        return container;
    },

    // Loading state management
    setLoading(element, isLoading = true) {
        if (isLoading) {
            element.classList.add('loading');
            element.disabled = true;
        } else {
            element.classList.remove('loading');
            element.disabled = false;
        }
    },

    // Format date for display
    formatDate(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    },

    // Format time for display
    formatDateTime(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    },

    // Format date and time on separate lines for status table
    formatDateTimeMultiLine(dateString) {
        if (!dateString) return '<span class="text-muted">-</span>';
        const date = new Date(dateString);

        const dateStr = date.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });

        const timeStr = date.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });

        return `<div class="text-center" style="line-height: 1.05;">
                    <div style="font-size: 0.744rem;">${dateStr}</div>
                    <div style="font-size: 0.686rem; color: #6c757d;">${timeStr}</div>
                </div>`;
    },

    // Debounce function for search inputs
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
};

// Legacy function for backward compatibility
function showToast(message, type = 'danger') {
    return Utils.showToast(message, type);
}

let currentPage = 1;
let lastSearchPayload = {};
let totalPatients = 0;
const perPage = 15;

// Patient Search Form Logic
const searchForm = document.getElementById('patient-search-form');
const clearFiltersBtn = document.getElementById('clear-filters-btn');
if (searchForm) {
    searchForm.addEventListener('submit', function(e) {
        e.preventDefault();
        currentPage = 1;
        doPatientSearch();
    });
}
if (clearFiltersBtn) {
    clearFiltersBtn.onclick = function() {
        searchForm.reset();
        currentPage = 1;
        // Clear table and stats
        const tableBody = document.getElementById('patient-table-body');
        if (tableBody) {
            // Restore the original placeholder row with correct colspan and classes
            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-muted py-4">
                        <i class="bi bi-search me-2"></i>
                        Search for patients to see results
                    </td>
                </tr>
            `;
        }
        const stats = document.getElementById('search-statistics');
        if (stats) stats.innerHTML = '';
        const pagination = document.getElementById('patient-pagination');
        if (pagination) pagination.innerHTML = '';
    };
}

function doPatientSearch(page = 1) {
    const name = searchForm.name.value.trim();
    const surName = searchForm.surName.value.trim();
    const dateOfBirth = searchForm.dateOfBirth.value.trim();
    const genderCode = searchForm.genderCode ? searchForm.genderCode.value.trim() : '';
    const genderID = searchForm.genderID ? searchForm.genderID.value.trim() : ''; // Backward compatibility

    // Use genderCode if available, fallback to genderID
    const gender = genderCode || genderID;

    // Validate required fields before showing loading animation
    if (!name && !surName && !dateOfBirth && !gender) {
        showToast('Please fill at least one search field.', 'danger');
        return Promise.reject('Validation failed');
    }

    // Ensure page is a valid number and update currentPage
    page = parseInt(page) || 1;
    currentPage = page;

    // Get the search button and show loading state
    const searchButton = searchForm.querySelector('button[type="submit"]');
    setButtonLoading(searchButton, true);

    // Prepare payload with both fields for backward compatibility
    lastSearchPayload = {name, surName, dateOfBirth, genderCode: gender, page, per_page: perPage};
    return fetch('/searchPatient', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(lastSearchPayload)
    })
    .then(r => r.json())
    .then(data => {
        totalPatients = data.total || 0;
        renderPatientTable(data.patients || []);
        renderPagination();
    })
    .catch(() => showToast('Error searching patients.', 'danger'))
    .finally(() => {
        // Always remove loading state when API call completes
        setButtonLoading(searchButton, false);
    });
}

// Enhanced Patient Table Rendering
function renderPatientTable(patients) {
    const tableBody = document.getElementById('patient-table-body');
    if (!tableBody) return;

    // Add loading state
    Utils.setLoading(tableBody.closest('.table-responsive'), true);

    setTimeout(() => {
        tableBody.innerHTML = '';
        // Render statistics/info above the table
        renderPatientStats();

        if (!patients.length) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-muted py-4">
                        <i class="bi bi-inbox me-2"></i>
                        No patients found matching your criteria
                    </td>
                </tr>`;
            Utils.setLoading(tableBody.closest('.table-responsive'), false);
            return;
        }

        let srNoStart = (currentPage - 1) * perPage + 1;
        patients.forEach((patient, idx) => {
            // Get gender code for display (prefer genderCode, fallback to genderID)
            const genderCode = patient.genderCode || patient.genderID || '';
            const genderDisplay = genderCode || '-';

            let row = `
                <tr class="table-row-hover">
                    <td class="fw-medium">${srNoStart + idx}</td>
                    <td class="fw-medium text-medical-primary">${patient.name || '-'}</td>
                    <td>${patient.surName || '-'}</td>
                    <td>${Utils.formatDate(patient.dateOfBirth)}</td>
                    <td>
                        ${genderDisplay}
                    </td>
                    <td class="text-center">
                        <input type="number"
                               class="form-control form-control-sm text-center actual-categories-input"
                               value="${patient.actualCategories || ''}"
                               placeholder="000"
                               min="1"
                               max="999"
                               maxlength="3"
                               data-patientUUID="${patient.patientUUID}"
                               title="Enter actual categories (1-999)"
                               style="font-size: 0.75rem; width: 80px; margin: 0 auto;">
                    </td>
                    <td class="text-center">
                        <button class="btn btn-outline-primary btn-sm barcode-btn"
                                data-patient='${JSON.stringify(patient)}'
                                title="Generate Barcode">
                            <i class="bi bi-qr-code me-1"></i>
                            <span class="d-none d-md-inline">Generate</span>
                        </button>
                    </td>
                </tr>`;
            tableBody.insertAdjacentHTML('beforeend', row);
        });

        Utils.setLoading(tableBody.closest('.table-responsive'), false);

        // Add event listeners for inline editing and barcode generation
        setupInlineActualCategoriesEditing();
        setupDirectBarcodeGeneration();

        enhanceTableInteractions();
    }, 300); // Small delay for better UX
}

function renderPatientStats() {
    // Remove old stats from top if they exist
    const oldStats = document.getElementById('search-statistics');
    if (oldStats) {
        oldStats.remove();
    }
    // Stats will now be rendered with pagination at the bottom
}

// Render Pagination Controls with Statistics
function renderPagination() {
    const tableResponsive = document.querySelector('.table-responsive');
    if (!tableResponsive) return;

    // Remove existing containers
    const existingStats = document.getElementById('patient-stats-footer');
    const existingPagination = document.getElementById('patient-pagination');
    if (existingStats) existingStats.remove();
    if (existingPagination) existingPagination.remove();

    const totalPages = Math.max(1, Math.ceil(totalPatients / perPage));

    // Ensure currentPage is within valid range
    if (currentPage > totalPages && totalPages > 0) {
        currentPage = totalPages;

    }

    // Calculate the actual records being shown on current page
    let startRecord = 0;
    let endRecord = 0;

    if (totalPatients > 0) {
        startRecord = (currentPage - 1) * perPage + 1;
        endRecord = Math.min(currentPage * perPage, totalPatients);

        // Ensure we don't show invalid ranges
        if (startRecord > totalPatients) {
            startRecord = totalPatients;
        }
        if (endRecord > totalPatients) {
            endRecord = totalPatients;
        }
    }



    // Create statistics section (between table and pagination)
    const statsContainer = document.createElement('div');
    statsContainer.id = 'patient-stats-footer';
    statsContainer.className = 'text-center py-1 border-top medical-stats-bar';
    // Create user-friendly showing text
    let showingText = '';
    if (totalPatients === 0) {
        showingText = '<strong class="text-medical-accent">No records found</strong>';
    } else {
        const recordsOnPage = endRecord - startRecord + 1;
        if (totalPatients === 1) {
            showingText = `<strong class="text-medical-accent">Showing 1 record</strong>`;
        } else if (recordsOnPage === 1) {
            showingText = `<strong class="text-medical-accent">Showing 1 record (${startRecord} of ${totalPatients} total)</strong>`;
        } else {
            showingText = `<strong class="text-medical-accent">Showing ${recordsOnPage} records (${startRecord}-${endRecord} of ${totalPatients} total)</strong>`;
        }
    }

    statsContainer.innerHTML = `
        <div class="text-muted small">
            <span class="me-4">${showingText}</span>
            <span class="me-3">•</span>
            <span class="me-3">Page <strong class="text-medical-secondary">${currentPage} of ${totalPages}</strong></span>
            <span class="me-3">•</span>
            <span>Total: <strong class="text-medical-primary">${totalPatients}</strong></span>
        </div>
    `;

    // Insert statistics after table
    tableResponsive.after(statsContainer);

    // Create pagination section (only if needed)
    if (totalPatients > perPage) {
        const paginationContainer = document.createElement('div');
        paginationContainer.id = 'patient-pagination';
        paginationContainer.className = 'd-flex justify-content-center mt-1';

        let pagination = document.createElement('nav');
        pagination.setAttribute('aria-label', 'Patient table pagination');
        let ul = document.createElement('ul');
        ul.className = 'pagination pagination-sm mb-0';

        // Previous
        let prev = document.createElement('li');
        prev.className = 'page-item' + (currentPage === 1 ? ' disabled' : '');
        prev.innerHTML = `<a class="page-link" href="#">Previous</a>`;
        prev.onclick = function(e) { e.preventDefault(); if (currentPage > 1) { currentPage--; doPatientSearch(currentPage); } };
        ul.appendChild(prev);

        // Page numbers (show up to 5 pages around current)
        let startPage = Math.max(1, currentPage - 2);
        let endPage = Math.min(totalPages, currentPage + 2);
        for (let i = startPage; i <= endPage; i++) {
            let li = document.createElement('li');
            li.className = 'page-item' + (i === currentPage ? ' active' : '');
            li.innerHTML = `<a class="page-link" href="#">${i}</a>`;
            li.onclick = function(e) { e.preventDefault(); if (currentPage !== i) { currentPage = i; doPatientSearch(currentPage); } };
            ul.appendChild(li);
        }

        // Next
        let next = document.createElement('li');
        next.className = 'page-item' + (currentPage === totalPages ? ' disabled' : '');
        next.innerHTML = `<a class="page-link" href="#">Next</a>`;
        next.onclick = function(e) { e.preventDefault(); if (currentPage < totalPages) { currentPage++; doPatientSearch(currentPage); } };
        ul.appendChild(next);

        pagination.appendChild(ul);
        paginationContainer.appendChild(pagination);

        // Insert pagination after statistics
        statsContainer.after(paginationContainer);
    }
}

// On page load, if form exists, do initial search
if (searchForm) {
    // Optionally, you can auto-search on load or wait for user
    // doPatientSearch();
}


// Add Patient Logic using Search Form
const addPatientBtn = document.getElementById('add-patient-btn');
if (addPatientBtn && searchForm) {
    // Monitor form fields to show/hide required indicators
    const requiredFields = ['name', 'surName', 'dateOfBirth', 'genderCode'];
    const requiredIndicators = ['name-required', 'surname-required', 'dob-required', 'gender-required'];

    function updateRequiredIndicators() {
        // Show/hide required indicators based on field state
        requiredFields.forEach((field, index) => {
            const indicator = document.getElementById(requiredIndicators[index]);
            const fieldValue = searchForm[field].value.trim();
            if (indicator) {
                // Show indicator if field is empty, hide if filled
                indicator.style.display = fieldValue ? 'none' : 'inline';
            }
        });
    }

    // Add event listeners to form fields
    requiredFields.forEach(field => {
        if (searchForm[field]) {
            searchForm[field].addEventListener('input', updateRequiredIndicators);
        }
    });

    // Initial check
    updateRequiredIndicators();

    // Add Patient button click handler
    addPatientBtn.onclick = function() {
        const name = searchForm.name.value.trim();
        const surName = searchForm.surName.value.trim();
        const dateOfBirth = searchForm.dateOfBirth.value.trim();
        const genderCode = searchForm.genderCode ? searchForm.genderCode.value.trim() : '';
        const genderID = searchForm.genderID ? searchForm.genderID.value.trim() : ''; // Backward compatibility
        const gender = genderCode || genderID;

        // Check for missing fields and provide specific feedback
        const missingFields = [];
        if (!name) missingFields.push('Name');
        if (!surName) missingFields.push('Surname');
        if (!dateOfBirth) missingFields.push('Date of Birth');
        if (!gender) missingFields.push('Gender');

        if (missingFields.length > 0) {
            const fieldList = missingFields.join(', ');
            showToast(`⚠️ Please fill the following required fields: ${fieldList}`, 'warning');

            // Highlight missing fields by showing their required indicators
            requiredFields.forEach((field, index) => {
                const indicator = document.getElementById(requiredIndicators[index]);
                const fieldValue = searchForm[field].value.trim();
                if (indicator && !fieldValue) {
                    indicator.style.display = 'inline';
                    // Add a brief highlight effect
                    const fieldElement = searchForm[field];
                    fieldElement.classList.add('is-invalid');
                    setTimeout(() => fieldElement.classList.remove('is-invalid'), 3000);
                }
            });
            return;
        }

        // Show loading state on add patient button
        setButtonLoading(addPatientBtn, true);

        const data = { name, surName, dateOfBirth, genderCode: gender, genderID: gender };

        fetch('/addPatient', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        })
        .then(r => r.json())
        .then(response => {
            if (response.error) {
                if (response.error === 'Patient already exists.') {
                    showToast('⚠️ Patient already exists.', 'warning');
                } else {
                    showToast(response.error, 'danger');
                }
            } else {
                showToast('✅ Patient added successfully!', 'success');
                // Perform search to show the newly added patient
                doPatientSearch(1);
            }
        })
        .catch(() => showToast('Error adding patient.', 'danger'))
        .finally(() => {
            // Always remove loading state when API call completes
            setButtonLoading(addPatientBtn, false);
        });
    };
}

// Inline ActualCategories Editing
function setupInlineActualCategoriesEditing() {
    const inputs = document.querySelectorAll('.actual-categories-input');
    inputs.forEach(input => {
        input.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                updateActualCategories(this);
            }
        });

        input.addEventListener('blur', function() {
            updateActualCategories(this);
        });

        // Restrict input to numbers only and enforce 1-999 range
        input.addEventListener('input', function() {
            let value = this.value.replace(/\D/g, ''); // Remove non-digits
            if (value.length > 3) {
                value = value.substring(0, 3); // Limit to 3 digits
            }
            // Enforce range 1-999
            if (value && parseInt(value) > 999) {
                value = '999';
            }
            // Prevent leading zeros (which would result in 0)
            if (value.length > 1 && value.startsWith('0')) {
                value = value.substring(1); // Remove leading zero
            }
            this.value = value;
        });
    });
}

function updateActualCategories(input) {
    const patientUUID = input.getAttribute('data-patientUUID');
    const newValue = input.value.trim();

    // Don't call API for empty values - just return silently
    if (newValue === '') {
        console.log('Empty value - no API call needed');
        return;
    }

    // Parse the value
    const categoryNum = parseInt(newValue);

    // Don't call API if value is 0 - just show warning
    if (categoryNum === 0) {
        showToast('⚠️ ActualCategories must be between 1-999. Enter 0 is not allowed.', 'warning');
        input.focus();
        input.classList.add('is-invalid');
        setTimeout(() => input.classList.remove('is-invalid'), 3000);
        return;
    }

    // Validate input range 1-999 (excluding 0)
    if (isNaN(categoryNum) || categoryNum < 1 || categoryNum > 999) {
        showToast('⚠️ ActualCategories must be a number between 1 and 999.', 'warning');
        input.focus();
        input.classList.add('is-invalid');
        setTimeout(() => input.classList.remove('is-invalid'), 3000);
        return;
    }

    // Only call API for valid range 1-999
    updatePatientCategoriesAPI(patientUUID, categoryNum.toString());
}

function updatePatientCategoriesAPI(patientUUID, actualCategories) {
    const data = {
        patientUUID: patientUUID,
        actualCategories: actualCategories
    };

    fetch('/updatePatientCategories', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    })
    .then(r => r.json())
    .then(response => {
        if (response.error) {
            showToast('❌ ' + response.error, 'danger');
        } else {
            showToast('✅ ActualCategories updated successfully!', 'success');
        }
    })
    .catch(() => showToast('❌ Error updating ActualCategories.', 'danger'));
}

// Direct Barcode Generation
function setupDirectBarcodeGeneration() {
    const barcodeButtons = document.querySelectorAll('.barcode-btn');
    barcodeButtons.forEach(button => {
        button.addEventListener('click', function() {
            const patient = JSON.parse(this.getAttribute('data-patient'));
            generateBarcodeDirectly(patient);
        });
    });
}

function generateBarcodeDirectly(patient) {
    // Get current actualCategories value from the input field
    const input = document.querySelector(`input[data-patientUUID="${patient.patientUUID}"]`);
    const actualCategories = input ? input.value.trim() : (patient.actualCategories || '');

    // Validate ActualCategories is not empty
    if (!actualCategories || actualCategories === '') {
        showToast('⚠️ Please enter ActualCategories first before generating barcode.', 'warning');
        if (input) {
            input.focus();
            input.classList.add('is-invalid');
            setTimeout(() => input.classList.remove('is-invalid'), 3000);
        }
        return;
    }

    // Validate ActualCategories is within range 1-999 (excluding 0)
    const categoryNum = parseInt(actualCategories);
    if (isNaN(categoryNum) || categoryNum < 1 || categoryNum > 999) {
        let message = '⚠️ ActualCategories must be a number between 1 and 999.';
        if (categoryNum === 0) {
            message = '⚠️ ActualCategories cannot be 0. Please enter a value between 1-999.';
        }
        showToast(message, 'warning');
        if (input) {
            input.focus();
            input.classList.add('is-invalid');
            setTimeout(() => input.classList.remove('is-invalid'), 3000);
        }
        return;
    }

    // Prepare complete payload for barcode generation API
    const data = {
        patientUUID: patient.patientUUID,
        name: patient.name || '',
        surName: patient.surName || '',
        dateOfBirth: patient.dateOfBirth || '',
        genderCode: patient.genderCode || '',
        genderName: patient.genderName || '',
        actualCategory: categoryNum.toString() // Ensure it's a string
    };

    // Show loading state
    const barcodeBtn = document.querySelector(`button[data-patient*="${patient.patientUUID}"]`);
    if (barcodeBtn) {
        barcodeBtn.disabled = true;
        barcodeBtn.innerHTML = '<i class="bi bi-hourglass-split me-1"></i><span class="d-none d-md-inline">Loading...</span>';
    }

    fetch('/generateBarcode', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.blob();
    })
    .then(blob => {
        // Create object URL for the PDF
        const url = window.URL.createObjectURL(blob);

        // Open PDF in new tab with print dialog
        const printWindow = window.open(url, '_blank');

        // Wait for the PDF to load, then trigger print dialog
        if (printWindow) {
            printWindow.onload = function() {
                // Small delay to ensure PDF is fully loaded
                setTimeout(() => {
                    printWindow.print(); // This opens the print dialog (Ctrl+P equivalent)
                }, 500);
            };

            // Fallback: if onload doesn't work, try after a delay
            setTimeout(() => {
                if (printWindow && !printWindow.closed) {
                    try {
                        printWindow.print();
                    } catch (e) {
                        console.log('Print dialog fallback triggered');
                    }
                }
            }, 1000);
        }

        showToast('✅ Barcode generated successfully! Print dialog opened.', 'success');

        // Clean up the object URL after a delay
        setTimeout(() => {
            window.URL.revokeObjectURL(url);
        }, 10000);

        // Refresh patient search to show updated actualCategories
        if (lastSearchPayload) {
            doPatientSearch(currentPage);
        }
    })
    .catch(error => {
        console.error('Barcode generation error:', error);
        showToast('❌ Error generating barcode. Please try again.', 'danger');
    })
    .finally(() => {
        // Restore button state
        if (barcodeBtn) {
            barcodeBtn.disabled = false;
            barcodeBtn.innerHTML = '<i class="bi bi-qr-code me-1"></i><span class="d-none d-md-inline">Generate</span>';
        }
    });
}

// ===== Status Tab Logic =====
let currentStatusPage = 1;
let lastStatusSearchPayload = {};
let totalStatuses = 0;
let statusPerPage = 15;

const statusSearchForm = document.getElementById('status-search-form');
const clearStatusFiltersBtn = document.getElementById('clear-status-filters-btn');
const loadAllStatusBtn = document.getElementById('load-all-status-btn');

if (statusSearchForm) {
    statusSearchForm.addEventListener('submit', function(e) {
        e.preventDefault();
        currentStatusPage = 1;
        doStatusSearch();
    });
}

// Load All Records button
if (loadAllStatusBtn) {
    loadAllStatusBtn.onclick = function() {
        // Clear all filters and load first page
        statusSearchForm.reset();

        // Show loading state on load all button
        setButtonLoading(loadAllStatusBtn, true);

        // Call doStatusSearch which will handle the loading state for search button
        // We need to manually handle the load all button state
        doStatusSearch(1)
            .then(() => {
                setButtonLoading(loadAllStatusBtn, false);
            })
            .catch(() => {
                setButtonLoading(loadAllStatusBtn, false);
            });
    };
}
if (clearStatusFiltersBtn) {
    clearStatusFiltersBtn.onclick = function() {
        statusSearchForm.reset();
        currentStatusPage = 1;
        // Clear table and stats
        const tableBody = document.getElementById('status-table-body');
        if (tableBody) tableBody.innerHTML = '<tr><td colspan="12" class="text-center text-muted py-4"><i class="bi bi-search me-2"></i>Search for status records to see results</td></tr>';
        const stats = document.getElementById('status-stats');
        if (stats) stats.innerHTML = '';
        const pagination = document.getElementById('status-pagination');
        if (pagination) pagination.innerHTML = '';
    };
}

function doStatusSearch(page = 1) {
    const name = statusSearchForm.name.value.trim();
    const surName = statusSearchForm.surName.value.trim();
    const dateOfBirth = statusSearchForm.dateOfBirth.value.trim();
    const genderName = statusSearchForm.genderName.value.trim();
    const status = statusSearchForm.status.value.trim();

    // Ensure page is a valid number and update currentStatusPage
    page = parseInt(page) || 1;
    currentStatusPage = page;



    // Get the search button and show loading state
    const searchButton = statusSearchForm.querySelector('button[type="submit"]');
    setButtonLoading(searchButton, true);

    // Allow search with no filters - will show all records with pagination
    let payload = {
        name: name || undefined,
        surName: surName || undefined,
        dateOfBirth: dateOfBirth || undefined,
        genderName: genderName || undefined,
        status: status || undefined,
        page,
        per_page: statusPerPage  // Use the variable instead of hardcoded value
    };
    lastStatusSearchPayload = payload;

    return fetch('/status', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
    })
    .then(r => r.json())
    .then(data => {
        if (data.statuses !== undefined) {
            totalStatuses = data.total || 0;
            currentStatusPage = page;
            statusPerPage = data.per_page || 15;
            renderStatusTable(data.statuses);
            renderStatusPagination();
            renderStatusStats();
        } else {
            console.error('No statuses in response:', data); // Debug log
            showToast(data.message || 'Error fetching statuses.', 'danger');
        }
    })
    .catch(err => {
        console.error('Status search error:', err); // Debug log
        showToast('Error searching statuses.', 'danger');
    })
    .finally(() => {
        // Always remove loading state when API call completes
        setButtonLoading(searchButton, false);
    });
}

function renderStatusTable(statuses) {
    console.log('renderStatusTable called with:', statuses); // Debug log
    const tableBody = document.getElementById('status-table-body');
    console.log('Table body element:', tableBody); // Debug log
    if (!tableBody) {
        console.error('status-table-body element not found!');
        return;
    }
    tableBody.innerHTML = '';
    renderStatusStats();
    if (!statuses.length) {
        console.log('No statuses to display');
        tableBody.innerHTML = '<tr><td colspan="12" class="text-center text-muted py-4"><i class="bi bi-inbox me-2"></i>No status records found matching your criteria.</td></tr>';
        return;
    }
    let srNoStart = (currentStatusPage - 1) * statusPerPage + 1;
    statuses.forEach((job, idx) => {
        // Approval actions (keeping for Actions column)
        let approvalActions = '';

        // Show approve/reject buttons only if status is "waiting for approval"
        if ((job.status || '').toLowerCase() === 'waiting for approval') {
            approvalActions = `
                <div class="btn-group" role="group">
                    <button class="btn btn-success btn-sm approve-status-btn"
                            data-patientUUID="${job.patientUUID}"
                            data-action="approved"
                            title="Approve (Irreversible)">
                        <i class="bi bi-check-lg"></i>
                        <span class="d-none d-md-inline ms-1">Approve</span>
                    </button>
                    <button class="btn btn-danger btn-sm approve-status-btn"
                            data-patientUUID="${job.patientUUID}"
                            data-action="rejected"
                            title="Reject (Irreversible)">
                        <i class="bi bi-x-lg"></i>
                        <span class="d-none d-md-inline ms-1">Reject</span>
                    </button>
                </div>
            `;
        } else {
            approvalActions = '<span class="text-muted small">No actions available</span>';
        }

        // Enhanced Status badge for all 6 status types
        let statusBadge = '';
        const statusLower = (job.status || '').toLowerCase();

        switch (statusLower) {
            case 'barcode generated':
                statusBadge = '<span class="badge bg-info">Barcode Generated</span>';
                break;
            case 'splitting started':
                statusBadge = '<span class="badge bg-primary">Splitting Started</span>';
                break;
            case 'splitting completed':
                statusBadge = '<span class="badge bg-success">Splitting Completed</span>';
                break;
            case 'waiting for approval':
                statusBadge = '<span class="badge bg-warning text-dark">Waiting for Approval</span>';
                break;
            case 'approved':
                statusBadge = '<span class="badge bg-success">Approved</span>';
                break;
            case 'rejected':
                statusBadge = '<span class="badge bg-danger">Rejected</span>';
                break;
            case 'error':
                statusBadge = '<span class="badge bg-danger">Error</span>';
                break;
            case 'waiting for s3 upload':
                statusBadge = '<span class="badge bg-warning text-dark">Waiting for S3 Upload</span>'; 
                break;
            case 'completed':
                statusBadge = '<span class="badge bg-success">Completed</span>';
                break;

            default:
                statusBadge = `<span class="badge bg-secondary">${job.status || 'Unknown'}</span>`;
        }

        // Error message badge (without symbols)
        let errorBadge = job.error_message === 'no' ?
            '<span class="badge bg-success">No</span>' :
            `<span class="badge bg-danger">${job.error_message}</span>`;

        // Categories display
        let actualCategoriesDisplay = job.actualCategories ?
            `<span class="fw-medium text-medical-primary">${job.actualCategories}</span>` :
            '<span class="text-muted">-</span>';

        let splittedCategoriesDisplay = job.splittedCategories ?
            `<span class="fw-medium text-success">${job.splittedCategories}</span>` :
            '<span class="text-muted">-</span>';

        // Updated time display with multi-line format
        // I am using 24 hourse formate time display

        let updatedTimeDisplay = job.updatedAt ?
            Utils.formatDateTimeMultiLine(job.updatedAt) :
            '<span class="text-muted">-</span>';

        // Patient information display
        let nameDisplay = job.name ? `<span class="fw-medium text-medical-primary">${job.name}</span>` : '<span class="text-muted">-</span>';
        let surnameDisplay = job.surName ? `<span class="fw-medium">${job.surName}</span>` : '<span class="text-muted">-</span>';
        let dobDisplay = job.dateOfBirth ? Utils.formatDate(job.dateOfBirth) : '<span class="text-muted">-</span>';
        let genderDisplay = job.genderCode ? `<span class="fw-medium">${job.genderCode}</span>` : '<span class="text-muted">-</span>';

        // Preview button
        let previewBtn = `
            <button class="btn btn-outline-primary btn-sm preview-files-btn"
                data-patientuuid="${job.patientUUID}"
                data-status="${job.status}"
                data-actualcategories="${job.actualCategories || ''}"
                data-splittedcategories="${job.splittedCategories || ''}">
                <i class="bi bi-eye"></i> Preview
            </button>
        `;

        let row = `<tr class="table-row-hover">
            <td class="fw-medium">${srNoStart + idx}</td>
            <td>${nameDisplay}</td>
            <td>${surnameDisplay}</td>
            <td class="text-center">${dobDisplay}</td>
            <td class="text-center">${genderDisplay}</td>
            <td>${statusBadge}</td>
            <td>${updatedTimeDisplay}</td>
            <td class="text-center">${errorBadge}</td>
            <td class="text-center">${actualCategoriesDisplay}</td>
            <td class="text-center">${splittedCategoriesDisplay}</td>
            <td class="text-center">${previewBtn}</td>
            <td class="text-center">${approvalActions || '<span class="text-muted">-</span>'}</td>
        </tr>`;
        tableBody.insertAdjacentHTML('beforeend', row);
    });
    // Attach event listeners for approve/reject buttons
    document.querySelectorAll('.approve-status-btn').forEach(btn => {
        btn.onclick = function() {
            const patientUUID = this.getAttribute('data-patientUUID');
            const action = this.getAttribute('data-action');
            approveStatus(patientUUID, action);
        };
    });

    // Attach event listeners for preview buttons
    document.querySelectorAll('.preview-files-btn').forEach(btn => {
        btn.onclick = function() {
            const patientUUID = btn.getAttribute('data-patientuuid');
            const status = btn.getAttribute('data-status');
            const actualCategories = btn.getAttribute('data-actualcategories');
            const splittedCategories = btn.getAttribute('data-splittedcategories');
            openPreviewPopup(patientUUID, {
                status,
                actualCategories,
                splittedCategories
            });
        };
    });
}

function approveStatus(patientUUID, action) {
    const actionText = action === 'approved' ? 'approve' : 'reject';
    const actionIcon = action === 'approved' ? '✓' : '✗';

    // Simple yes/no confirmation
    const confirmed = confirm(`${actionIcon} ${actionText.toUpperCase()} Status\n\nThis action cannot be undone. Are you sure you want to continue?`);

    if (!confirmed) {
        Utils.showToast('Action cancelled.', 'info');
        return;
    }

    // Show loading state
    const buttons = document.querySelectorAll(`[data-patientUUID="${patientUUID}"]`);
    buttons.forEach(btn => Utils.setLoading(btn, true));

    fetch('/approveStatus', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({patientUUID: patientUUID, action: action})
    })
    .then(r => r.json())
    .then(data => {
        buttons.forEach(btn => Utils.setLoading(btn, false));
        console.log({data})
        if (data.status === 'sucess') {
            Utils.showToast(`Status ${action} successfully! Change is permanent.`, 'success', 4000);
            doStatusSearch(currentStatusPage);
            // If the preview popup is open for this patient, update its status immediately
            if (window.currentPreviewExtraData && currentPreviewPatientUUID === patientUUID) {
                // Update the status in the extraData and re-render the popup status badge
                let newStatus = '';
                if (action === 'approved') newStatus = 'Approved';
                else if (action === 'rejected') newStatus = 'Rejected';
                else newStatus = action;
                window.currentPreviewExtraData.status = newStatus;
                // Hide approve/reject buttons and show status badge
                const approveBtn = document.getElementById('preview-approve-btn');
                const rejectBtn = document.getElementById('preview-reject-btn');
                let statusTextElem = document.getElementById('preview-status-text');
                const closeBtn = approveBtn && approveBtn.parentElement ? approveBtn.parentElement.querySelector('button.btn-light') : null;
                if (!statusTextElem) {
                    statusTextElem = document.createElement('span');
                    statusTextElem.id = 'preview-status-text';
                    statusTextElem.style.fontWeight = 'bold';
                    statusTextElem.style.fontSize = '0.9rem';
                    statusTextElem.style.marginLeft = '8px';
                }
                approveBtn.style.display = 'none';
                rejectBtn.style.display = 'none';
                // Render status as a badge with the same color logic as the table
                const status = newStatus.toLowerCase();
                let badgeClass = 'bg-secondary';
                switch (status) {
                    case 'barcode generated':
                    case 'splitting started':
                        badgeClass = 'bg-info';
                        break;
                    case 'splitting completed':
                        badgeClass = 'bg-primary';
                        break;
                    case 'waiting for approval':
                    case 'waiting for s3 upload':
                        badgeClass = 'bg-warning text-dark';
                        break;
                    case 'approved':
                    case 'completed':
                        badgeClass = 'bg-success';
                        break;
                    case 'rejected':
                    case 'error':
                        badgeClass = 'bg-danger';
                        break;
                    default:
                        badgeClass = 'bg-secondary';
                }
                statusTextElem.innerHTML = `<span class="badge ${badgeClass}" style="font-size:0.95em;">${newStatus}</span>`;
                statusTextElem.style.color = '';
                // Place status text just before the close button (right side)
                if (closeBtn && closeBtn.parentElement) {
                    closeBtn.parentElement.insertBefore(statusTextElem, closeBtn);
                }
                statusTextElem.style.display = '';
            }
        } else {
            Utils.showToast(data.error || 'Failed to update status.', 'danger');
        }
    })
    .catch(err => {
        buttons.forEach(btn => Utils.setLoading(btn, false));
        Utils.showToast('Error updating status: ' + err.message, 'danger');
    });
}

function renderStatusStats() {
    // Remove old stats from top if they exist
    const oldStats = document.getElementById('status-statistics');
    if (oldStats) {
        oldStats.remove();
    }
    // Stats will now be rendered with pagination at the bottom
}

function renderStatusPagination() {
    const tableResponsive = document.querySelector('.table-responsive');
    if (!tableResponsive) return;

    // Remove existing containers
    const existingStats = document.getElementById('status-stats-footer');
    const existingPagination = document.getElementById('status-pagination');
    if (existingStats) existingStats.remove();
    if (existingPagination) existingPagination.remove();

    const totalPages = Math.max(1, Math.ceil(totalStatuses / statusPerPage));

    // Ensure currentStatusPage is within valid range
    if (currentStatusPage > totalPages && totalPages > 0) {
        currentStatusPage = totalPages;

    }

    // Calculate the actual records being shown on current page
    let startRecord = 0;
    let endRecord = 0;

    if (totalStatuses > 0) {
        startRecord = (currentStatusPage - 1) * statusPerPage + 1;
        endRecord = Math.min(currentStatusPage * statusPerPage, totalStatuses);

        // Ensure we don't show invalid ranges
        if (startRecord > totalStatuses) {
            startRecord = totalStatuses;
        }
        if (endRecord > totalStatuses) {
            endRecord = totalStatuses;
        }
    }



    // Create statistics section (between table and pagination)
    const statsContainer = document.createElement('div');
    statsContainer.id = 'status-stats-footer';
    statsContainer.className = 'text-center py-1 border-top medical-stats-bar';
    // Create user-friendly showing text
    let showingText = '';
    if (totalStatuses === 0) {
        showingText = '<strong class="text-medical-accent">No records found</strong>';
    } else {
        const recordsOnPage = endRecord - startRecord + 1;
        if (totalStatuses === 1) {
            showingText = `<strong class="text-medical-accent">Showing 1 record</strong>`;
        } else if (recordsOnPage === 1) {
            showingText = `<strong class="text-medical-accent">Showing 1 record (${startRecord} of ${totalStatuses} total)</strong>`;
        } else {
            showingText = `<strong class="text-medical-accent">Showing ${recordsOnPage} records (${startRecord}-${endRecord} of ${totalStatuses} total)</strong>`;
        }
    }

    statsContainer.innerHTML = `
        <div class="text-muted small">
            <span class="me-4">${showingText}</span>
            <span class="me-3">•</span>
            <span class="me-3">Page <strong class="text-medical-secondary">${currentStatusPage} of ${totalPages}</strong></span>
            <span class="me-3">•</span>
            <span>Total: <strong class="text-medical-primary">${totalStatuses}</strong></span>
        </div>
    `;

    // Insert statistics after table
    tableResponsive.after(statsContainer);

    // Create pagination section (only if needed)
    if (totalStatuses > statusPerPage) {
        const paginationContainer = document.createElement('div');
        paginationContainer.id = 'status-pagination';
        paginationContainer.className = 'd-flex justify-content-center mt-1';

        let pagination = document.createElement('nav');
        pagination.setAttribute('aria-label', 'Status table pagination');
        let ul = document.createElement('ul');
        ul.className = 'pagination pagination-sm mb-0';

        // Previous
        let prev = document.createElement('li');
        prev.className = 'page-item' + (currentStatusPage === 1 ? ' disabled' : '');
        prev.innerHTML = `<a class="page-link" href="#">Previous</a>`;
        prev.onclick = function(e) { e.preventDefault(); if (currentStatusPage > 1) { currentStatusPage--; doStatusSearch(currentStatusPage); } };
        ul.appendChild(prev);

        // Page numbers
        let startPage = Math.max(1, currentStatusPage - 2);
        let endPage = Math.min(totalPages, currentStatusPage + 2);
        for (let i = startPage; i <= endPage; i++) {
            let li = document.createElement('li');
            li.className = 'page-item' + (i === currentStatusPage ? ' active' : '');
            li.innerHTML = `<a class="page-link" href="#">${i}</a>`;
            li.onclick = function(e) { e.preventDefault(); if (currentStatusPage !== i) { currentStatusPage = i; doStatusSearch(currentStatusPage); } };
            ul.appendChild(li);
        }

        // Next
        let next = document.createElement('li');
        next.className = 'page-item' + (currentStatusPage === totalPages ? ' disabled' : '');
        next.innerHTML = `<a class="page-link" href="#">Next</a>`;
        next.onclick = function(e) { e.preventDefault(); if (currentStatusPage < totalPages) { currentStatusPage++; doStatusSearch(currentStatusPage); } };
        ul.appendChild(next);

        pagination.appendChild(ul);
        paginationContainer.appendChild(pagination);

        // Insert pagination after statistics
        statsContainer.after(paginationContainer);
    }
}

// Optionally, auto-search on load for status tab
if (statusSearchForm) {
    // doStatusSearch();
}

// Enhanced Hospital Dashboard JavaScript with Icon Management

// ========== GENDER MANAGEMENT ==========
function loadGenderOptions() {
    fetch('/getGenderOptions')
        .then(r => r.json())
        .then(data => {
            if (data.status === 'success') {
                populateGenderDropdowns(data.genders);
            }
        })
        .catch(err => {
            console.error('Error loading gender options:', err);
            // Fallback to basic options
            const fallbackGenders = [
                {code: 'M', name: 'Male'},
                {code: 'F', name: 'Female'},
                {code: 'U', name: 'Other Gender'}
            ];
            populateGenderDropdowns(fallbackGenders);
        });
}

function populateGenderDropdowns(genders) {
    // Find all gender dropdowns (including genderName for status search)
    const genderSelects = document.querySelectorAll('select[name="genderCode"], select[name="genderID"], select[name="genderName"]');

    genderSelects.forEach(select => {
        // Keep the first option (placeholder)
        const firstOption = select.querySelector('option[value=""]');
        const placeholder = firstOption ? firstOption.textContent : 'Select Gender';
        select.innerHTML = '';

        // Add placeholder option
        const placeholderOption = document.createElement('option');
        placeholderOption.value = '';
        placeholderOption.textContent = placeholder;
        select.appendChild(placeholderOption);

        // Add gender options
        genders.forEach(gender => {
            const option = document.createElement('option');
            // For genderName dropdown (status search), use name as value
            if (select.name === 'genderName') {
                option.value = gender.name;
                option.textContent = gender.name;
            } else {
                // For genderCode dropdown (patient search/add), use code as value
                option.value = gender.code;
                option.textContent = gender.name;
            }
            select.appendChild(option);
        });
    });
}

document.addEventListener('DOMContentLoaded', function() {
    // Load gender options first
    loadGenderOptions();

    // Add icons to buttons automatically
    addIconsToButtons();

    // Initialize tooltips if Bootstrap is available
    if (typeof bootstrap !== 'undefined') {
        var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    }

    // Auto-load status data if we're on the status tab
    if (window.location.pathname === '/statusTab' || window.location.pathname.includes('statusTab')) {
        // Wait a bit for the DOM to be fully ready
        setTimeout(() => {
            console.log('Auto-loading status data...');
            if (document.getElementById('status-search-form')) {
                console.log('Status form found, calling doStatusSearch...');
                doStatusSearch(1); // Auto-load first page of status records
            } else {
                console.error('Status form not found!');
            }
        }, 500); // Increased timeout
    }
});

// Function to add icons to buttons based on their content and classes
function addIconsToButtons() {
    const buttons = document.querySelectorAll('.btn');
    
    buttons.forEach(button => {
        // Skip if button already has an icon
        if (button.querySelector('i') || button.querySelector('.bi')) {
            return;
        }
        
        const text = button.textContent.toLowerCase().trim();
        const classes = button.className.toLowerCase();
        let iconClass = '';
        
        // Determine icon based on button text and classes
        if (text.includes('search') || text.includes('find')) {
            iconClass = 'bi bi-search';
        } else if (text.includes('add') || text.includes('create') || text.includes('new')) {
            iconClass = 'bi bi-plus-circle';
        } else if (text.includes('edit') || text.includes('modify') || text.includes('update')) {
            iconClass = 'bi bi-pencil-square';
        } else if (text.includes('delete') || text.includes('remove')) {
            iconClass = 'bi bi-trash';
        } else if (text.includes('save') || text.includes('submit')) {
            iconClass = 'bi bi-check-circle';
        } else if (text.includes('cancel') || text.includes('close')) {
            iconClass = 'bi bi-x-circle';
        } else if (text.includes('download') || text.includes('export')) {
            iconClass = 'bi bi-download';
        } else if (text.includes('upload') || text.includes('import')) {
            iconClass = 'bi bi-upload';
        } else if (text.includes('view') || text.includes('show') || text.includes('details')) {
            iconClass = 'bi bi-eye';
        } else if (text.includes('print')) {
            iconClass = 'bi bi-printer';
        } else if (text.includes('refresh') || text.includes('reload')) {
            iconClass = 'bi bi-arrow-clockwise';
        } else if (text.includes('filter')) {
            iconClass = 'bi bi-funnel';
        } else if (text.includes('sort')) {
            iconClass = 'bi bi-sort-down';
        } else if (text.includes('approve') || text.includes('accept')) {
            iconClass = 'bi bi-check-circle';
        } else if (text.includes('reject') || text.includes('deny')) {
            iconClass = 'bi bi-x-circle';
        } else if (text.includes('back') || text.includes('return')) {
            iconClass = 'bi bi-arrow-left';
        } else if (text.includes('next') || text.includes('continue')) {
            iconClass = 'bi bi-arrow-right';
        } else if (classes.includes('btn-primary')) {
            iconClass = 'bi bi-check-circle';
        } else if (classes.includes('btn-success')) {
            iconClass = 'bi bi-check-circle';
        } else if (classes.includes('btn-danger')) {
            iconClass = 'bi bi-exclamation-triangle';
        } else if (classes.includes('btn-warning')) {
            iconClass = 'bi bi-exclamation-circle';
        } else {
            iconClass = 'bi bi-gear'; // Default icon
        }
        
        // Add icon to button
        if (iconClass) {
            const icon = document.createElement('i');
            icon.className = iconClass;
            button.insertBefore(icon, button.firstChild);
        }
    });
}

// Enhanced status badge styling
function updateStatusBadges() {
    const badges = document.querySelectorAll('.badge');
    
    badges.forEach(badge => {
        const text = badge.textContent.toLowerCase().trim();
        
        // Add status indicators
        if (!badge.querySelector('.status-indicator')) {
            const indicator = document.createElement('span');
            indicator.className = 'status-indicator';
            
            if (text.includes('completed') || text.includes('approved') || text.includes('success')) {
                indicator.classList.add('status-success');
            } else if (text.includes('pending') || text.includes('waiting') || text.includes('warning')) {
                indicator.classList.add('status-warning');
            } else if (text.includes('failed') || text.includes('error') || text.includes('rejected')) {
                indicator.classList.add('status-danger');
            }
            
            badge.insertBefore(indicator, badge.firstChild);
        }
    });
}

// Enhanced status badge updates
function updateStatusBadges() {
    // Update badges when content loads
    setTimeout(() => {
        const badges = document.querySelectorAll('.badge');
        badges.forEach(badge => {
            const text = badge.textContent.toLowerCase();
            if (text.includes('approved') || text.includes('success')) {
                badge.classList.add('bg-success');
            } else if (text.includes('pending') || text.includes('waiting')) {
                badge.classList.add('bg-warning');
            } else if (text.includes('failed') || text.includes('error')) {
                badge.classList.add('bg-danger');
            }
        });
    }, 100);
}

// Enhanced table interactions
function enhanceTableInteractions() {
    const tables = document.querySelectorAll('.table');
    
    tables.forEach(table => {
        // Add hover effects to table rows
        const rows = table.querySelectorAll('tbody tr');
        rows.forEach(row => {
            row.addEventListener('mouseenter', function() {
                this.style.transform = 'scale(1.01)';
            });
            
            row.addEventListener('mouseleave', function() {
                this.style.transform = 'scale(1)';
            });
        });
    });
}

// Initialize enhanced interactions
document.addEventListener('DOMContentLoaded', function() {
    enhanceTableInteractions();
    updateStatusBadges();
});

// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});

// Utility functions for button loading states

function setButtonLoading(button, isLoading = true) {
    if (!button) return;
    if (isLoading) {
        button.disabled = true;
        button.dataset.originalText = button.innerHTML;
        button.innerHTML = '<i class="bi bi-hourglass-split me-2"></i>Processing...';
    } else {
        button.disabled = false;
        if (button.dataset.originalText) {
            button.innerHTML = button.dataset.originalText;
            delete button.dataset.originalText;
        }
    }
}

// Enhanced Toast/Notification with close button and auto-hide
function showToast(message, type = 'info', duration = 3000) {
    // Remove any existing toast
    let oldToast = document.getElementById('custom-toast');
    if (oldToast) {
        oldToast.remove();
    }

    // Create toast container
    const toast = document.createElement('div');
    toast.id = 'custom-toast';
    toast.className = `custom-toast alert alert-${type} d-flex align-items-center justify-content-between fade show`;
    toast.style.position = 'fixed';
    toast.style.top = '32px';
    toast.style.left = '50%';
    toast.style.transform = 'translateX(-50%)';
    toast.style.zIndex = '9999';
    toast.style.minWidth = '260px';
    toast.style.maxWidth = '400px';
    toast.style.boxShadow = '0 2px 12px rgba(0,0,0,0.12)';
    toast.style.transition = 'opacity 0.3s';
    toast.style.backgroundColor = 'rgba(255,255,255,0.8)'; // 20% light transparent

    // Toast content
    toast.innerHTML = `
        <span class="me-2">${message}</span>
        <button type="button" class="btn-close ms-2" aria-label="Close" style="outline:none;"></button>
    `;

    // Close button logic
    const closeBtn = toast.querySelector('.btn-close');
    closeBtn.onclick = function() {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    };

    // Auto-hide after duration
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, duration);

    document.body.appendChild(toast);
}

// Patch Utils.showToast to use enhanced toast
if (typeof Utils !== 'undefined') {
    Utils.showToast = showToast;
}

// Add fade-in animation to cards
const observerOptions = {
    threshold: 0.1,
    rootMargin: '0px 0px -50px 0px'
};

const observer = new IntersectionObserver(function(entries) {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.classList.add('fade-in');
        }
    });
}, observerOptions);

document.querySelectorAll('.card').forEach(card => {
    observer.observe(card);
});

// ========== FILES PREVIEW FUNCTIONALITY ==========

let currentPreviewPatientUUID = null;
// Add approve/reject logic for preview popup
function setupPreviewPopupActions(previewJob) {
    const approveBtn = document.getElementById('preview-approve-btn');
    const rejectBtn = document.getElementById('preview-reject-btn');
    if (!approveBtn || !rejectBtn || !previewJob) return;
    // Enable/disable based on backend logic
    approveBtn.disabled = !previewJob.action_allowed;
    rejectBtn.disabled = !previewJob.action_allowed;
    approveBtn.onclick = function() {
        if (!previewJob.action_allowed) return;
        approveStatus(previewJob.patientUUID, 'approved');
    };
    rejectBtn.onclick = function() {
        if (!previewJob.action_allowed) return;
        approveStatus(previewJob.patientUUID, 'rejected');
    };
}

// Unified file serving API helper functions
async function fetchFileFromAPI(patientUUID, fileType, fileName = null) {
    try {
        const payload = {
            patientUUID: patientUUID,
            fileType: fileType
        };

        if (fileName) {
            payload.fileName = fileName;
        }

        const response = await fetch('/files/serve', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        return response;
    } catch (error) {
        console.error('Error fetching file:', error);
        throw error;
    }
}

function loadThumbnailForFile(patientUUID, fileName, imgElement) {
    try {
        console.log(`Loading thumbnail for patientUUID: ${patientUUID}, fileName: ${fileName}`);

        // Create a unique URL for the thumbnail using the API endpoint
        const thumbnailUrl = `/files/serve?patientUUID=${encodeURIComponent(patientUUID)}&fileType=thumbnail&fileName=${encodeURIComponent(fileName)}`;
        console.log(`Thumbnail URL: ${thumbnailUrl}`);

        // Find the fallback div (it's a sibling of the img element)
        const container = imgElement.parentElement;
        const fallbackDiv = container.querySelector('.d-flex.align-items-center.justify-content-center');

        // Show loading state initially
        imgElement.style.display = 'none';
        imgElement.style.opacity = '0';
        if (fallbackDiv) {
            fallbackDiv.style.display = 'flex';
            fallbackDiv.style.visibility = 'visible';
            fallbackDiv.style.opacity = '1';
            const fallbackText = fallbackDiv.querySelector('p');
            if (fallbackText) {
                fallbackText.textContent = 'Loading...';
                fallbackText.className = 'text-muted small mb-0';
            }
        }

        // Set up error handling before setting src
        imgElement.onerror = function() {
            console.error('Error loading thumbnail image for:', fileName);
            console.error('Thumbnail URL that failed:', thumbnailUrl);

            // Show fallback with error message
            imgElement.style.display = 'none';
            imgElement.style.opacity = '0';
            if (fallbackDiv) {
                fallbackDiv.style.display = 'flex';
                fallbackDiv.style.visibility = 'visible';
                fallbackDiv.style.opacity = '1';
                const fallbackText = fallbackDiv.querySelector('p');
                if (fallbackText) {
                    fallbackText.textContent = 'Thumbnail Not Available';
                    fallbackText.className = 'text-warning small mb-0';
                }
            }
        };

        // Set up success handling
        imgElement.onload = function() {
            console.log('Thumbnail loaded successfully for:', fileName);
            // Hide the fallback completely
            if (fallbackDiv) {
                fallbackDiv.style.display = 'none';
                fallbackDiv.style.visibility = 'hidden';
                fallbackDiv.style.opacity = '0';
            }
            // Show the image
            imgElement.style.display = 'block';
            imgElement.style.opacity = '1';
            imgElement.style.position = 'relative';
            imgElement.style.zIndex = '10';

            // Ensure the container shows the image properly
            const thumbnailContainer = imgElement.closest('.thumbnail-container');
            if (thumbnailContainer) {
                thumbnailContainer.style.background = 'transparent';
            }
        };

        // Set the src to trigger loading
        imgElement.src = thumbnailUrl;

        // Add a timeout to handle cases where the image takes too long to load
        setTimeout(() => {
            if (imgElement.style.display === 'none') {
                // If still not loaded after 3 seconds, show fallback
                imgElement.onerror();
            }
        }, 3000);

    } catch (error) {
        console.error('Error setting up thumbnail:', error);
        console.error('PatientUUID:', patientUUID, 'FileName:', fileName);

        // Find the fallback div
        const container = imgElement.parentElement;
        const fallbackDiv = container.querySelector('.d-flex.align-items-center.justify-content-center');

        // Show fallback with error
        imgElement.style.display = none;
        imgElement.style.opacity = '0';
        if (fallbackDiv) {
            fallbackDiv.style.display = 'flex';
            fallbackDiv.style.visibility = 'visible';
            fallbackDiv.style.opacity = '1';
            const fallbackText = fallbackDiv.querySelector('p');
            if (fallbackText) {
                fallbackText.textContent = 'Error Loading Thumbnail';
                fallbackText.className = 'text-danger small mb-0';
            }
        }
    }
}

function openPreviewPopup(patientUUID, extraData = {}) {
    // Only add/update the 'Total Thumbnails' count span on the right of the existing Split Categories heading
    const categoriesHeader = document.querySelector('#preview-categories-container')?.parentElement?.querySelector('.p-2.border-bottom.bg-white h6');
    if (categoriesHeader) {
        // Remove any previous count span
        const oldCount = categoriesHeader.querySelector('.total-thumbnails-count');
        if (oldCount) oldCount.remove();
        // Get count value
        let splitCount = extraData.splittedCategories;
        if (splitCount === null || splitCount === undefined || splitCount === '' || isNaN(splitCount)) splitCount = 0;
        // Add count span to the right (do not touch the heading text)
        const countSpan = document.createElement('span');
        countSpan.className = 'total-thumbnails-count float-end text-primary fw-bold';
        countSpan.style.fontSize = '0.85em';
        countSpan.innerHTML = `Total Thumbnails: <span>${splitCount}</span>`;
        categoriesHeader.appendChild(countSpan);
    }
    currentPreviewPatientUUID = patientUUID;
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById('filesPreviewModal'));
    modal.show();

    // Save extraData for later use
    window.currentPreviewExtraData = extraData;

    // Reset states and show loading
    showPreviewLoading();
    resetPDFViewer();
    resetPatientInfo();


    // Set split/actual display using extraData
    updateSplitCountDisplay(extraData.splittedCategories, extraData.actualCategories);

    // Show/hide approve/reject buttons or status text
    const approveBtn = document.getElementById('preview-approve-btn');
    const rejectBtn = document.getElementById('preview-reject-btn');
    let statusTextElem = document.getElementById('preview-status-text');
    const closeBtn = approveBtn && approveBtn.parentElement ? approveBtn.parentElement.querySelector('button.btn-light') : null;
    if (!statusTextElem) {
        // Create status text element if not present
        statusTextElem = document.createElement('span');
        statusTextElem.id = 'preview-status-text';
        statusTextElem.style.fontWeight = 'bold';
        statusTextElem.style.fontSize = '0.9rem';
        statusTextElem.style.marginLeft = '8px';
    }
    if ((extraData.status || '').toLowerCase() === 'waiting for approval') {
        approveBtn.style.display = '';
        rejectBtn.style.display = '';
        // Remove status text if present
        if (statusTextElem.parentElement) statusTextElem.parentElement.removeChild(statusTextElem);
    } else {
        approveBtn.style.display = 'none';
        rejectBtn.style.display = 'none';
        // Render status as a badge with the same color logic as the table
        const status = (extraData.status || '').toLowerCase();
        let badgeClass = 'bg-secondary';
        switch (status) {
            case 'barcode generated':
            case 'splitting started':
                badgeClass = 'bg-info';
                break;
            case 'splitting completed':
                badgeClass = 'bg-primary';
                break;
            case 'waiting for approval':
            case 'waiting for s3 upload':
                badgeClass = 'bg-warning text-dark';
                break;

            case 'approved':
            case 'completed':
                badgeClass = 'bg-success';
                break;
            case 'rejected':
            case 'error':
                badgeClass = 'bg-danger';
                break;
            
                
            default:
                badgeClass = 'bg-secondary';
        }
        statusTextElem.innerHTML = `<span class="badge ${badgeClass}" style="font-size:0.95em;">${extraData.status || ''}</span>`;
        statusTextElem.style.color = '';
        // Place status text just before the close button (right side)
        if (closeBtn && closeBtn.parentElement) {
            closeBtn.parentElement.insertBefore(statusTextElem, closeBtn);
        }
        statusTextElem.style.display = '';
    }

    // Load files data (for thumbnails etc)
    loadFilesData(patientUUID);
}

function resetPatientInfo() {
    // Reset patient info to loading state
    document.getElementById('preview-patient-name').textContent = 'Loading...';
    document.getElementById('preview-patient-surname').textContent = '';
    document.getElementById('preview-patient-uuid').textContent = 'Loading...';
    document.getElementById('preview-parent-file').textContent = 'Loading...';
    document.getElementById('preview-split-count').textContent = '0';

    // Reset parent file button
    const parentFileBtn = document.getElementById('preview-parent-file-btn');
    parentFileBtn.disabled = true;
    parentFileBtn.style.display = 'none';
}

function showPreviewLoading() {
    document.getElementById('preview-loading').classList.remove('d-none');
    document.getElementById('preview-error').classList.add('d-none');
    document.getElementById('preview-categories-container').classList.add('d-none');
    document.getElementById('preview-no-files').classList.add('d-none');
}

function showPreviewError(message = 'An error occurred while loading the files.') {
    document.getElementById('preview-loading').classList.add('d-none');
    document.getElementById('preview-error').classList.remove('d-none');
    document.getElementById('preview-categories-container').classList.add('d-none');
    document.getElementById('preview-no-files').classList.add('d-none');
    document.getElementById('preview-error-message').textContent = message;
}

function showPreviewContent() {
    document.getElementById('preview-loading').classList.add('d-none');
    document.getElementById('preview-error').classList.add('d-none');
}

function showNoFiles() {
    document.getElementById('preview-loading').classList.add('d-none');
    document.getElementById('preview-error').classList.add('d-none');
    document.getElementById('preview-categories-container').classList.add('d-none');
    document.getElementById('preview-no-files').classList.remove('d-none');
}

function showCategoriesContainer() {
    document.getElementById('preview-loading').classList.add('d-none');
    document.getElementById('preview-error').classList.add('d-none');
    document.getElementById('preview-categories-container').classList.remove('d-none');
    document.getElementById('preview-no-files').classList.add('d-none');
}

function resetPDFViewer() {
    const pdfContainer = document.getElementById('preview-pdf-container');
    const currentFileSpan = document.getElementById('preview-current-file');
    const downloadBtn = document.getElementById('preview-download-btn');
    const fullscreenBtn = document.getElementById('preview-fullscreen-btn');

    // Reset to default state
    pdfContainer.innerHTML = `
        <div class="text-center">
            <i class="bi bi-file-earmark-pdf" style="font-size: 3rem; color: #6c757d; opacity: 0.6;"></i>
            <p class="mt-3 mb-0" style="font-size: 0.9rem; color: #495057;">Click on a category thumbnail to view the PDF</p>
        </div>
    `;
    pdfContainer.style.backgroundColor = '#f8f9fa';

    currentFileSpan.textContent = 'Select a file to preview';
    downloadBtn.style.display = 'none';
    fullscreenBtn.style.display = 'none';
}

function retryLoadPreview() {
    if (currentPreviewPatientUUID) {
        showPreviewLoading();
        loadFilesData(currentPreviewPatientUUID);
    }
}

function loadFilesData(patientUUID) {
    fetch(`/filesdata/${patientUUID}`)
        .then(response => {
            if (!response.ok) {
                if (response.status === 404) {
                    throw new Error('No files data found for this patient.');
                }
                throw new Error(`Server error: ${response.status}`);
            }
            return response.json();
        })
        .then(result => {
            console.log('Files data API response:', result);
            if (result.status === 'success' && result.data) {
                console.log('Files data received:', result.data);
                displayFilesData(result.data);
            } else {
                console.error('Invalid response format:', result);
                throw new Error('Invalid response format');
            }
        })
        .catch(error => {
            console.error('Error loading files data:', error);
            showPreviewError(error.message);
        });
}

function displayFilesData(filesData) {
    console.log('Displaying files data:', filesData);

    // Update patient information with professional formatting
    const patientName = filesData.name || 'Unknown';
    const patientSurname = filesData.surName || 'Patient';
    const patientUUID = filesData.patientUUID || 'N/A';

    // Display patient name and surname
    document.getElementById('preview-patient-name').textContent = patientName;
    document.getElementById('preview-patient-surname').textContent = patientSurname;
    document.getElementById('preview-patient-uuid').textContent = patientUUID;

    // Update parent file info with professional formatting
    const parentFileName = filesData.parentFile || '';
    const parentFileElement = document.getElementById('preview-parent-file');

    if (parentFileName && parentFileName !== '' && parentFileName !== '-') {
        // Format the parent file name for better display
        let displayName = parentFileName
            .replace(/_/g, ' ')
            .replace(/\b\w/g, l => l.toUpperCase());

        // Add .pdf extension for display
        displayName = displayName + '.pdf';

        parentFileElement.textContent = displayName;
        parentFileElement.setAttribute('title', `Full filename: ${parentFileName}.pdf`);

        // Setup parent file viewer button
        const parentFileBtn = document.getElementById('preview-parent-file-btn');
        parentFileBtn.onclick = function() {
            openParentPDFInViewer(parentFileName, patientUUID);
        };
        parentFileBtn.disabled = false;
        parentFileBtn.classList.remove('btn-secondary');
        parentFileBtn.classList.add('btn-light');
        parentFileBtn.style.display = 'inline-block';
    } else {
        parentFileElement.textContent = 'No parent file available';
        const parentFileBtn = document.getElementById('preview-parent-file-btn');
        parentFileBtn.onclick = null;
        parentFileBtn.disabled = true;
        parentFileBtn.classList.remove('btn-light');
        parentFileBtn.classList.add('btn-secondary');
        parentFileBtn.style.display = 'none';
    }

    // Update split categories count display using the same logic as popup
    // Use the values from window.currentPreviewExtraData if available, else fallback to filesData
    let splitted = null;
    let actual = null;
    if (window.currentPreviewExtraData) {
        splitted = window.currentPreviewExtraData.splittedCategories;
        actual = window.currentPreviewExtraData.actualCategories;
    }
    // If not available, fallback to filesData
    const splittedFiles = filesData.splittedFiles || [];
    if ((splitted === null || splitted === undefined) && splittedFiles) {
        splitted = splittedFiles.length;
    }
    if ((actual === null || actual === undefined) && filesData.actualCategories !== undefined) {
        actual = filesData.actualCategories;
    }
    updateSplitCountDisplay(splitted, actual);

    console.log('Patient Info:', { name: patientName, surname: patientSurname, uuid: patientUUID });
    console.log('Parent File:', parentFileName);
    console.log('Split files count:', splittedFiles.length);
    console.log('Split files data:', splittedFiles);

    if (splittedFiles.length === 0) {
        showNoFiles();
        console.log('No split files found, showing no-files message');
    } else {
        showCategoriesContainer();
        console.log('Rendering categories list with', splittedFiles.length, 'files');
        renderCategoriesList(splittedFiles, patientUUID);
    }

    showPreviewContent();
}

function renderCategoriesList(splittedFiles, patientUUID) {
    const categoriesList = document.getElementById('preview-categories-list');
    categoriesList.innerHTML = '';

    // Sort files by sequence number
    const sortedFiles = [...splittedFiles].sort((a, b) => (a.sequenceNo || 0) - (b.sequenceNo || 0));

    sortedFiles.forEach(file => {
        const categoryItem = createCategoryThumbnail(file, patientUUID);
        categoriesList.appendChild(categoryItem);
    });
}

function createCategoryThumbnail(file, patientUUID) {
    const cardDiv = document.createElement('div');
    cardDiv.className = 'thumbnail-card';
    cardDiv.setAttribute('data-filename', file.fileName);
    cardDiv.setAttribute('data-category', file.categorieName);

    cardDiv.innerHTML = `
        <div class="thumbnail-image-container">
            <img class="thumbnail-image"
                 style="display: none;"
                 alt="PDF Thumbnail">
            <div class="thumbnail-fallback">
                <i class="bi bi-file-earmark-pdf" style="font-size: 2rem; opacity: 0.6;"></i>
            </div>
            <div class="thumbnail-sequence">${file.sequenceNo || 1}</div>
        </div>
        <div class="thumbnail-category-name" title="${file.categorieName}">
            ${file.categorieName}
        </div>
    `;

    // Add click handler
    cardDiv.addEventListener('click', function() {
        selectCategory(this, file, patientUUID);
    });

    // Load thumbnail
    const thumbnailImg = cardDiv.querySelector('.thumbnail-image');
    loadThumbnailForCategory(patientUUID, file.fileName, thumbnailImg, cardDiv);

    return cardDiv;
}

function loadThumbnailForCategory(patientUUID, fileName, imgElement, containerDiv) {
    try {
        console.log(`Loading thumbnail for patientUUID: ${patientUUID}, fileName: ${fileName}`);

        const thumbnailUrl = `/files/serve?patientUUID=${encodeURIComponent(patientUUID)}&fileType=thumbnail&fileName=${encodeURIComponent(fileName)}`;
        console.log(`Thumbnail URL: ${thumbnailUrl}`);



        imgElement.onload = function() {
            console.log(`Thumbnail loaded successfully for ${fileName}`);
            // Show thumbnail with perfect fit - no white space
            imgElement.style.display = 'block';

            // Hide the fallback completely
            const fallbackDiv = containerDiv.querySelector('.thumbnail-fallback');
            if (fallbackDiv) {
                fallbackDiv.style.display = 'none';
            }
        };

        imgElement.onerror = function() {
            console.log(`Thumbnail failed to load for ${fileName}`);
            // Hide the thumbnail image
            imgElement.style.display = 'none';

            // Show the fallback
            const fallbackDiv = containerDiv.querySelector('.thumbnail-fallback');
            if (fallbackDiv) {
                fallbackDiv.style.display = 'flex';
            }
        };

        imgElement.src = thumbnailUrl;

    } catch (error) {
        console.error('Error loading thumbnail:', error);
        imgElement.style.display = 'none';
    }
}

function selectCategory(categoryElement, file, patientUUID) {
    // Remove active class from all categories
    document.querySelectorAll('.thumbnail-card').forEach(card => {
        card.classList.remove('active');
    });

    // Add active class to selected category
    categoryElement.classList.add('active');

    // Load PDF in the right panel
    loadPDFInViewer(file.fileName, file.categorieName, patientUUID);
}

async function loadPDFInViewer(fileName, categoryName, patientUUID) {
    const pdfContainer = document.getElementById('preview-pdf-container');
    const currentFileSpan = document.getElementById('preview-current-file');
    const downloadBtn = document.getElementById('preview-download-btn');
    const fullscreenBtn = document.getElementById('preview-fullscreen-btn');

    // Show loading state
    pdfContainer.innerHTML = `
        <div class="text-center">
            <div class="spinner-border mb-3" role="status" style="width: 2rem; height: 2rem; color: #2c5aa0;">
                <span class="visually-hidden">Loading...</span>
            </div>
            <p class="mb-0" style="color: #495057;">Loading PDF...</p>
        </div>
    `;
    pdfContainer.style.backgroundColor = '#f8f9fa';

    try {
        // Use the unified API to get the PDF file
        const response = await fetchFileFromAPI(patientUUID, 'split', fileName);
        const blob = await response.blob();
        const pdfUrl = URL.createObjectURL(blob);

        // Create iframe for PDF viewing
        const iframe = document.createElement('iframe');
        iframe.src = pdfUrl;
        iframe.className = 'pdf-viewer-frame';
        iframe.style.cssText = 'width: 100%; height: 100%; border: none; border-radius: 8px;';

        iframe.onload = function() {
            // Update header
            currentFileSpan.textContent = `${categoryName} - ${fileName}.pdf`;

            // Show action buttons
            downloadBtn.style.display = 'inline-block';
            fullscreenBtn.style.display = 'inline-block';

            // Setup download button
            downloadBtn.onclick = function() {
                const link = document.createElement('a');
                link.href = pdfUrl;
                link.download = `${fileName}.pdf`;
                link.click();
            };

            // Setup fullscreen button
            fullscreenBtn.onclick = function() {
                if (iframe.requestFullscreen) {
                    iframe.requestFullscreen();
                }
            };

            // Clean up the object URL after loading
            setTimeout(() => {
                URL.revokeObjectURL(pdfUrl);
            }, 1000);
        };

        iframe.onerror = function() {
            showPDFError('Failed to load PDF file');
        };

        // Replace loading content with iframe
        pdfContainer.innerHTML = '';
        pdfContainer.appendChild(iframe);

    } catch (error) {
        console.error('Error loading PDF:', error);
        showPDFError('Error loading PDF file');
    }
}

async function openParentPDFInViewer(parentFileName, patientUUID) {
    const pdfContainer = document.getElementById('preview-pdf-container');
    const currentFileSpan = document.getElementById('preview-current-file');
    const downloadBtn = document.getElementById('preview-download-btn');
    const fullscreenBtn = document.getElementById('preview-fullscreen-btn');

    // Clear category selection
    document.querySelectorAll('.category-thumbnail').forEach(thumb => {
        thumb.classList.remove('active');
    });

    // Show loading state
    pdfContainer.innerHTML = `
        <div class="text-center">
            <div class="spinner-border mb-3" role="status" style="width: 2rem; height: 2rem; color: #2c5aa0;">
                <span class="visually-hidden">Loading...</span>
            </div>
            <p class="mb-0" style="color: #495057;">Loading Parent PDF...</p>
        </div>
    `;
    pdfContainer.style.backgroundColor = '#f8f9fa';

    try {
        // Use the unified API to get the parent PDF file
        const response = await fetchFileFromAPI(patientUUID, 'parent');
        const blob = await response.blob();
        const pdfUrl = URL.createObjectURL(blob);

        const iframe = document.getElementById('pdf-viewer-frame');
        iframe.src = pdfUrl;

        iframe.onload = function() {
            document.getElementById('pdf-viewer-loading').classList.add('d-none');
            document.getElementById('pdf-viewer-error').classList.add('d-none');
            document.getElementById('pdf-viewer-frame').classList.remove('d-none');

            // Clean up the object URL after loading
            setTimeout(() => {
                URL.revokeObjectURL(pdfUrl);
            }, 1000);
        };

        iframe.onerror = function() {
            showPDFError('Failed to load parent PDF file');
        };

        // Replace loading content with iframe
        pdfContainer.innerHTML = '';
        pdfContainer.appendChild(iframe);

    } catch (error) {
        console.error('Error fetching parent PDF:', error);
        showPDFError('Error loading parent PDF file');
    }
}

function showPDFError(message) {
    const pdfContainer = document.getElementById('preview-pdf-container');
    const currentFileSpan = document.getElementById('preview-current-file');
    const downloadBtn = document.getElementById('preview-download-btn');
    const fullscreenBtn = document.getElementById('preview-fullscreen-btn');

    pdfContainer.innerHTML = `
        <div class="text-center">
            <i class="bi bi-exclamation-triangle" style="font-size: 3rem; color: #ffc107;"></i>
            <p class="mt-3 mb-0" style="font-size: 0.9rem; color: #495057;">${message}</p>
        </div>
    `;
    pdfContainer.style.backgroundColor = '#f8f9fa';

    currentFileSpan.textContent = 'Error loading file';
    downloadBtn.style.display = 'none';
    fullscreenBtn.style.display = 'none';
}

function createFileCard(file, patientUUID) {
    const col = document.createElement('div');
    // Portrait format optimized: col-6 (2 cols), col-md-4 (3 cols), col-xl-3 (4 cols on very large screens)
    col.className = 'col-6 col-md-4 col-xl-3 mb-4';

    col.innerHTML = `
        <div class="card h-100 shadow-sm file-card border-0" style="cursor: pointer; transition: all 0.3s ease; border-radius: 8px; overflow: hidden;">
            <!-- Portrait Thumbnail Section -->
            <div class="position-relative thumbnail-container" style="height: 280px; overflow: hidden; background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%); cursor: pointer;" onclick="openPDFViewer('${file.fileName}', '${file.categorieName}', '${patientUUID}')">
                <img class="card-img-top thumbnail-img"
                     style="width: 100%; height: 100%; object-fit: cover; transition: all 0.3s ease; padding: 6px; display: none;"
                     alt="PDF Thumbnail">
                <div class="d-flex align-items-center justify-content-center"
                     style="width: 100%; height: 100%; position: absolute; top: 0; left: 0; background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);">
                    <div class="text-center">
                        <div class="bg-primary bg-opacity-10 rounded p-3 mx-auto mb-3" style="width: 80px; height: 100px; display: flex; align-items: center; justify-content: center; border-radius: 8px;">
                            <i class="bi bi-file-earmark-pdf text-primary" style="font-size: 2.5rem;"></i>
                        </div>
                        <p class="small text-muted mb-0 fw-medium" style="font-size: 0.8rem; line-height: 1.2;">
                            Loading PDF...
                        </p>
                    </div>
                </div>
                <!-- Sequence Badge -->
                <div class="position-absolute top-0 end-0 m-2">
                    <span class="badge shadow-sm" style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%); color: #ffffff; border: 2px solid #ffffff; font-size: 0.7rem; padding: 0.3rem 0.5rem; font-weight: 700; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.3); box-shadow: 0 2px 6px rgba(0, 0, 0, 0.3);">
                        #${file.sequenceNo || 0}
                    </span>
                </div>
                <!-- Hover Overlay -->
                <div class="position-absolute top-0 start-0 w-100 h-100 d-flex align-items-center justify-content-center thumbnail-overlay"
                     style="background: rgba(0,0,0,0.8); opacity: 0; transition: opacity 0.3s ease; pointer-events: none;">
                    <div class="text-center text-white">
                        <div class="bg-white bg-opacity-20 rounded-circle p-3 mx-auto mb-3" style="width: 60px; height: 60px; display: flex; align-items: center; justify-content: center;">
                            <i class="bi bi-eye text-white" style="font-size: 1.5rem;"></i>
                        </div>
                        <div class="fw-bold mb-1" style="font-size: 0.9rem;">Click to View</div>
                        <div class="small opacity-75" style="font-size: 0.75rem;">
                            ${file.categorieName || 'Unknown Category'}
                        </div>
                    </div>
                </div>
            </div>

            <div class="card-body p-2" style="background: white; cursor: pointer;" onclick="openPDFViewer('${file.fileName}', '${file.categorieName}', '${patientUUID}')">
                <h6 class="card-title mb-0 fw-bold text-center" title="${file.categorieName || 'Unknown Category'}" style="color: #2c3e50; font-size: 0.85rem; line-height: 1.3; word-wrap: break-word;">
                    ${file.categorieName || 'Unknown Category'}
                </h6>
            </div>
        </div>
    `;

    // Load thumbnail using the new API
    const thumbnailImg = col.querySelector('.thumbnail-img');
    loadThumbnailForFile(patientUUID, file.fileName, thumbnailImg);

    // Add compact hover effects
    const card = col.querySelector('.file-card');
    const thumbnail = col.querySelector('.thumbnail-img');
    const overlay = col.querySelector('.thumbnail-overlay');

    card.addEventListener('mouseenter', function() {
        this.style.transform = 'translateY(-2px)';
        this.style.boxShadow = '0 8px 25px rgba(0,0,0,0.15)';

        if (thumbnail && thumbnail.style.display !== 'none') {
            thumbnail.style.transform = 'scale(1.05)';
        }

        if (overlay) {
            overlay.style.opacity = '1';
        }
    });

    card.addEventListener('mouseleave', function() {
        this.style.transform = 'translateY(0)';
        this.style.boxShadow = '0 2px 8px rgba(0,0,0,0.1)';

        if (thumbnail && thumbnail.style.display !== 'none') {
            thumbnail.style.transform = 'scale(1)';
        }

        if (overlay) {
            overlay.style.opacity = '0';
        }
    });

    return col;
}

async function openPDFViewer(fileName, categoryName, patientUUID) {
    // Show PDF viewer modal
    const pdfModal = new bootstrap.Modal(document.getElementById('pdfViewerModal'));
    pdfModal.show();

    // Update title
    document.getElementById('pdf-viewer-title').textContent = `${categoryName} - ${fileName}.pdf`;

    // Show loading state
    document.getElementById('pdf-viewer-loading').classList.remove('d-none');
    document.getElementById('pdf-viewer-error').classList.add('d-none');
    document.getElementById('pdf-viewer-frame').classList.add('d-none');

    try {
        // Use the unified API to get the PDF file
        const response = await fetchFileFromAPI(patientUUID, 'split', fileName);
        const blob = await response.blob();
        const pdfUrl = URL.createObjectURL(blob);

        const iframe = document.getElementById('pdf-viewer-frame');
        iframe.src = pdfUrl;

        iframe.onload = function() {
            document.getElementById('pdf-viewer-loading').classList.add('d-none');
            document.getElementById('pdf-viewer-error').classList.add('d-none');
            document.getElementById('pdf-viewer-frame').classList.remove('d-none');

            // Clean up the object URL after loading
            setTimeout(() => {
                URL.revokeObjectURL(pdfUrl);
            }, 1000);
        };

        iframe.onerror = function() {
            showPDFError('Failed to load PDF file');
        };

    } catch (error) {
        console.error('Error fetching PDF:', error);
        showPDFError('Error loading PDF file');
    }
}

async function openParentPDFViewer(parentFileName, patientUUID) {
    // Show PDF viewer modal
    const pdfModal = new bootstrap.Modal(document.getElementById('pdfViewerModal'));
    pdfModal.show();

    // Update title
    document.getElementById('pdf-viewer-title').textContent = `Parent Document - ${parentFileName}.pdf`;

    // Show loading state
    document.getElementById('pdf-viewer-loading').classList.remove('d-none');
    document.getElementById('pdf-viewer-error').classList.add('d-none');
    document.getElementById('pdf-viewer-frame').classList.add('d-none');

    try {
        // Use the unified API to get the parent PDF file
        const response = await fetchFileFromAPI(patientUUID, 'parent');
        const blob = await response.blob();
        const pdfUrl = URL.createObjectURL(blob);

        const iframe = document.getElementById('pdf-viewer-frame');
        iframe.src = pdfUrl;

        iframe.onload = function() {
            document.getElementById('pdf-viewer-loading').classList.add('d-none');
            document.getElementById('pdf-viewer-error').classList.add('d-none');
            document.getElementById('pdf-viewer-frame').classList.remove('d-none');

            // Clean up the object URL after loading
            setTimeout(() => {
                URL.revokeObjectURL(pdfUrl);
            }, 1000);
        };

        iframe.onerror = function() {
            showPDFError('Failed to load parent PDF file');
        };

    } catch (error) {
        console.error('Error fetching parent PDF:', error);
        showPDFError('Error loading parent PDF file');
    }
}

function setupApprovalButtons(patientUUID) {
    const approvalActionsDiv = document.getElementById('preview-approval-actions');
    const approveBtn = document.querySelector('.preview-approve-btn');
    const rejectBtn = document.querySelector('.preview-reject-btn');

    if (!patientUUID) {
        approvalActionsDiv.classList.add('d-none');
        return;
    }

    // Show approval buttons
    approvalActionsDiv.classList.remove('d-none');

    // Setup approve button
    approveBtn.onclick = function() {
        approveStatusFromPreview(patientUUID, 'approved');
    };

    // Setup reject button
    rejectBtn.onclick = function() {
        approveStatusFromPreview(patientUUID, 'rejected');
    };
}

function approveStatusFromPreview(patientUUID, action) {
    const actionText = action === 'approved' ? 'approve' : 'reject';
    const actionIcon = action === 'approved' ? '✓' : '✗';

    // Simple yes/no confirmation
    const confirmed = confirm(`${actionIcon} ${actionText.toUpperCase()} Status\n\nThis action cannot be undone. Are you sure you want to continue?`);

    if (!confirmed) {
        Utils.showToast('Action cancelled.', 'info');
        return;
    }

    // Show loading state on buttons
    const approveBtn = document.querySelector('.preview-approve-btn');
    const rejectBtn = document.querySelector('.preview-reject-btn');

    Utils.setLoading(approveBtn, true);
    Utils.setLoading(rejectBtn, true);

    fetch('/approveStatus', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({patientUUID: patientUUID, action: action})
    })
    .then(response => response.json())
    .then(data => {
        Utils.setLoading(approveBtn, false);
        Utils.setLoading(rejectBtn, false);

        if (data.error) {
            Utils.showToast(data.error, 'danger');
        } else {
            Utils.showToast(`Status ${actionText}d successfully!`, 'success');

            // Close the preview modal
            const previewModal = bootstrap.Modal.getInstance(document.getElementById('filesPreviewModal'));
            if (previewModal) {
                previewModal.hide();
            }

            // Refresh the status table if we're on the status page
            if (typeof doStatusSearch === 'function') {
                doStatusSearch(currentStatusPage || 1);
            }
        }
    })
    .catch(error => {
        Utils.setLoading(approveBtn, false);
        Utils.setLoading(rejectBtn, false);
        console.error('Error:', error);
        Utils.showToast('Error processing request.', 'danger');
    });
}
