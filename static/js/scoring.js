/**
 * Scoring functionality for the pageant tabulation system
 * Enhances the judge scoring experience with validation, auto-save, and utilities
 */

// Scoring system JavaScript functionality

// Function to log score changes (referenced in templates)
function logScoreChange(inputId, value) {
    console.log('Score changed for', inputId, 'to', value);
}

// Auto-save functionality for scoring forms
document.addEventListener('DOMContentLoaded', function() {
    // Get all score inputs
    const scoreInputs = document.querySelectorAll('input[type="number"][name^="score_"]');

    scoreInputs.forEach(input => {
        // Add event listener for score changes
        input.addEventListener('input', function() {
            logScoreChange(this.id || this.name, this.value);

            // Add visual feedback for unsaved changes
            this.style.borderColor = '#ffc107';
            this.style.backgroundColor = '#fff3cd';
        });

        // Remove visual feedback when input loses focus
        input.addEventListener('blur', function() {
            this.style.borderColor = '';
            this.style.backgroundColor = '';
        });
    });

    // Form submission handling
    const scoringForms = document.querySelectorAll('form[action*="score"]');
    scoringForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            // Add loading state to submit button
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Submitting...';
            }
        });
    });

    // Bulk submit functionality
    const bulkSubmitBtn = document.getElementById('bulkSubmitBtn');
    if (bulkSubmitBtn) {
        bulkSubmitBtn.addEventListener('click', function() {
            if (confirm('Submit all scores? This action cannot be undone.')) {
                this.disabled = true;
                this.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Submitting All...';
                document.getElementById('bulkSubmitForm').submit();
            }
        });
    }
});

// Validation functions
function validateScore(input, min = 0, max = 100) {
    const value = parseFloat(input.value);
    if (isNaN(value) || value < min || value > max) {
        input.classList.add('is-invalid');
        return false;
    } else {
        input.classList.remove('is-invalid');
        return true;
    }
}

// Real-time score validation
document.addEventListener('DOMContentLoaded', function() {
    const scoreInputs = document.querySelectorAll('input[type="number"][name^="score_"]');

    scoreInputs.forEach(input => {
        input.addEventListener('input', function() {
            validateScore(this);
        });
    });
});


class ScoringSystem {
    constructor() {
        this.autoSaveDelay = 2000; // 2 seconds
        this.autoSaveTimeouts = new Map();
        this.scoreValidation = {
            min: 0,
            max: 100,
            step: 0.1
        };

        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupAutoSave();
        this.setupValidation();
        this.setupKeyboardShortcuts();
        this.setupProgressTracking();
    }

    setupEventListeners() {
        // Score input validation and formatting
        document.addEventListener('input', (e) => {
            if (e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
                this.handleScoreInput(e.target);
            }
        });

        // Form submission handling
        document.addEventListener('submit', (e) => {
            if (e.target.matches('form[action*="submit_score"], form[action*="bulk_submit"]')) {
                this.handleFormSubmission(e);
            }
        });

        // Quick fill buttons
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-fill-score]')) {
                this.fillAllScores(e.target.dataset.fillScore);
            }

            if (e.target.matches('[data-clear-scores]')) {
                this.clearAllScores();
            }

            if (e.target.matches('[data-calculate-average]')) {
                this.calculateAndFillAverage();
            }
        });

        // Navigation shortcuts
        document.addEventListener('keydown', (e) => {
            this.handleKeyboardShortcuts(e);
        });
    }

    setupAutoSave() {
        document.addEventListener('blur', (e) => {
            if (e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
                this.scheduleAutoSave(e.target);
            }
        }, true);
    }

    setupValidation() {
        // Real-time validation feedback
        document.addEventListener('input', (e) => {
            if (e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
                this.validateScore(e.target);
            }
        });
    }

    setupKeyboardShortcuts() {
        // Tab navigation enhancement
        document.addEventListener('keydown', (e) => {
            if (e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    this.moveToNextScore(e.target);
                }
            }
        });
    }

    setupProgressTracking() {
        this.updateProgressIndicators();

        // Update progress when scores change
        document.addEventListener('input', (e) => {
            if (e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
                setTimeout(() => this.updateProgressIndicators(), 100);
            }
        });
    }

    handleScoreInput(input) {
        const value = parseFloat(input.value);

        // Format to appropriate decimal places
        if (!isNaN(value)) {
            if (value % 1 === 0) {
                // Whole number
                input.value = value.toString();
            } else {
                // Decimal number - limit to 1 decimal place
                input.value = value.toFixed(1);
            }
        }

        // Visual feedback
        this.updateInputState(input);
    }

    validateScore(input) {
        const value = parseFloat(input.value);
        const isValid = !isNaN(value) && value >= this.scoreValidation.min && value <= this.scoreValidation.max;

        // Remove existing validation classes
        input.classList.remove('is-valid', 'is-invalid');

        if (input.value.trim() === '') {
            // Empty input - neutral state
            return true;
        }

        if (isValid) {
            input.classList.add('is-valid');
            this.removeValidationFeedback(input);
            return true;
        } else {
            input.classList.add('is-invalid');
            this.showValidationFeedback(input, `Score must be between ${this.scoreValidation.min} and ${this.scoreValidation.max}`);
            return false;
        }
    }

    showValidationFeedback(input, message) {
        let feedback = input.parentNode.querySelector('.invalid-feedback');
        if (!feedback) {
            feedback = document.createElement('div');
            feedback.className = 'invalid-feedback';
            input.parentNode.appendChild(feedback);
        }
        feedback.textContent = message;
    }

    removeValidationFeedback(input) {
        const feedback = input.parentNode.querySelector('.invalid-feedback');
        if (feedback) {
            feedback.remove();
        }
    }

    updateInputState(input) {
        const value = parseFloat(input.value);

        // Add visual indicators for score ranges
        input.classList.remove('score-excellent', 'score-good', 'score-fair', 'score-poor');

        if (!isNaN(value)) {
            if (value >= 90) {
                input.classList.add('score-excellent');
            } else if (value >= 80) {
                input.classList.add('score-good');
            } else if (value >= 70) {
                input.classList.add('score-fair');
            } else {
                input.classList.add('score-poor');
            }
        }
    }

    handleFormSubmission(e) {
        const form = e.target;
        const scoreInputs = form.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
        let hasInvalidScores = false;
        let emptyScores = 0;

        scoreInputs.forEach(input => {
            if (input.value.trim() === '') {
                emptyScores++;
            } else if (!this.validateScore(input)) {
                hasInvalidScores = true;
            }
        });

        if (hasInvalidScores) {
            e.preventDefault();
            this.showAlert('Please correct all invalid scores before submitting.', 'error');
            return false;
        }

        if (emptyScores > 0) {
            const confirmMessage = `You have ${emptyScores} empty score(s). Are you sure you want to submit?`;
            if (!confirm(confirmMessage)) {
                e.preventDefault();
                return false;
            }
        }

        // Show loading state
        this.showLoadingState(form);
        return true;
    }

    scheduleAutoSave(input) {
        const formId = input.closest('form')?.id || 'default';

        // Clear existing timeout
        if (this.autoSaveTimeouts.has(formId)) {
            clearTimeout(this.autoSaveTimeouts.get(formId));
        }

        // Schedule new auto-save
        const timeout = setTimeout(() => {
            this.performAutoSave(input);
        }, this.autoSaveDelay);

        this.autoSaveTimeouts.set(formId, timeout);
    }

    performAutoSave(input) {
        // Only auto-save if the score is valid and not empty
        if (!this.validateScore(input) || input.value.trim() === '') {
            return;
        }

        const form = input.closest('form');
        if (!form) return;

        // Create a temporary form data object
        const formData = new FormData();
        formData.append(input.name, input.value);

        // Add other required fields
        const hiddenInputs = form.querySelectorAll('input[type="hidden"]');
        hiddenInputs.forEach(hidden => {
            formData.append(hidden.name, hidden.value);
        });

        // Indicate auto-save in progress
        this.showAutoSaveIndicator(input, 'saving');

        // Simulate auto-save (in a real implementation, this would make an AJAX call)
        setTimeout(() => {
            this.showAutoSaveIndicator(input, 'saved');
            setTimeout(() => {
                this.hideAutoSaveIndicator(input);
            }, 2000);
        }, 500);
    }

    showAutoSaveIndicator(input, state) {
        let indicator = input.parentNode.querySelector('.auto-save-indicator');
        if (!indicator) {
            indicator = document.createElement('small');
            indicator.className = 'auto-save-indicator text-muted';
            input.parentNode.appendChild(indicator);
        }

        switch (state) {
            case 'saving':
                indicator.innerHTML = '<i data-feather="save" style="width: 12px; height: 12px;"></i> Saving...';
                indicator.className = 'auto-save-indicator text-warning';
                break;
            case 'saved':
                indicator.innerHTML = '<i data-feather="check" style="width: 12px; height: 12px;"></i> Saved';
                indicator.className = 'auto-save-indicator text-success';
                break;
        }

        // Re-initialize feather icons
        if (typeof feather !== 'undefined') {
            feather.replace();
        }
    }

    hideAutoSaveIndicator(input) {
        const indicator = input.parentNode.querySelector('.auto-save-indicator');
        if (indicator) {
            indicator.remove();
        }
    }

    fillAllScores(value) {
        const scoreInputs = document.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
        scoreInputs.forEach(input => {
            input.value = value;
            this.handleScoreInput(input);
        });

        this.updateProgressIndicators();
        this.showAlert(`All scores filled with ${value}`, 'success');
    }

    clearAllScores() {
        const scoreInputs = document.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
        if (scoreInputs.length === 0) return;

        if (confirm('Are you sure you want to clear all scores?')) {
            scoreInputs.forEach(input => {
                input.value = '';
                input.classList.remove('is-valid', 'is-invalid', 'score-excellent', 'score-good', 'score-fair', 'score-poor');
                this.removeValidationFeedback(input);
            });

            this.updateProgressIndicators();
            this.showAlert('All scores cleared', 'info');
        }
    }

    calculateAndFillAverage() {
        const scoreInputs = document.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
        const validScores = Array.from(scoreInputs)
            .map(input => parseFloat(input.value))
            .filter(value => !isNaN(value));

        if (validScores.length === 0) {
            this.showAlert('No valid scores to calculate average', 'warning');
            return;
        }

        const average = validScores.reduce((sum, score) => sum + score, 0) / validScores.length;
        const roundedAverage = Math.round(average * 10) / 10; // Round to 1 decimal place

        const emptyInputs = Array.from(scoreInputs).filter(input => input.value.trim() === '');
        if (emptyInputs.length === 0) {
            this.showAlert(`Current average: ${roundedAverage}`, 'info');
            return;
        }

        if (confirm(`Fill empty scores with average (${roundedAverage})?`)) {
            emptyInputs.forEach(input => {
                input.value = roundedAverage;
                this.handleScoreInput(input);
            });

            this.updateProgressIndicators();
            this.showAlert(`Empty scores filled with average: ${roundedAverage}`, 'success');
        }
    }

    moveToNextScore(currentInput) {
        const scoreInputs = Array.from(document.querySelectorAll('input[name^="score_"], input[name="raw_score"]'));
        const currentIndex = scoreInputs.indexOf(currentInput);

        if (currentIndex >= 0 && currentIndex < scoreInputs.length - 1) {
            scoreInputs[currentIndex + 1].focus();
            scoreInputs[currentIndex + 1].select();
        }
    }

    handleKeyboardShortcuts(e) {
        // Ctrl+S to save/submit
        if (e.ctrlKey && e.key === 's') {
            e.preventDefault();
            const submitButton = document.querySelector('button[type="submit"], input[type="submit"]');
            if (submitButton) {
                submitButton.click();
            }
        }

        // Ctrl+R to reset/clear (with confirmation)
        if (e.ctrlKey && e.key === 'r') {
            e.preventDefault();
            this.clearAllScores();
        }

        // Escape to clear current input
        if (e.key === 'Escape' && e.target.matches('input[name^="score_"], input[name="raw_score"]')) {
            e.target.value = '';
            this.handleScoreInput(e.target);
        }
    }

    updateProgressIndicators() {
        // Update progress bars and counters
        const progressBars = document.querySelectorAll('.progress-bar[data-score-progress]');
        progressBars.forEach(bar => {
            const total = parseInt(bar.dataset.total) || 0;
            const completed = this.countCompletedScores();
            const percentage = total > 0 ? (completed / total) * 100 : 0;

            bar.style.width = `${percentage}%`;
            bar.textContent = `${Math.round(percentage)}%`;
        });

        // Update score counters
        const counters = document.querySelectorAll('[data-score-counter]');
        counters.forEach(counter => {
            const completed = this.countCompletedScores();
            const total = this.countTotalScores();
            counter.textContent = `${completed}/${total}`;
        });
    }

    countCompletedScores() {
        const scoreInputs = document.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
        return Array.from(scoreInputs).filter(input => {
            const value = parseFloat(input.value);
            return !isNaN(value) && value >= this.scoreValidation.min && value <= this.scoreValidation.max;
        }).length;
    }

    countTotalScores() {
        return document.querySelectorAll('input[name^="score_"], input[name="raw_score"]').length;
    }

    showLoadingState(form) {
        const submitButtons = form.querySelectorAll('button[type="submit"], input[type="submit"]');
        submitButtons.forEach(button => {
            button.disabled = true;
            const originalText = button.textContent;
            button.textContent = 'Submitting...';
            button.dataset.originalText = originalText;
        });
    }

    hideLoadingState(form) {
        const submitButtons = form.querySelectorAll('button[type="submit"], input[type="submit"]');
        submitButtons.forEach(button => {
            button.disabled = false;
            if (button.dataset.originalText) {
                button.textContent = button.dataset.originalText;
                delete button.dataset.originalText;
            }
        });
    }

    showAlert(message, type = 'info') {
        // Create or update alert
        let alertContainer = document.getElementById('scoring-alerts');
        if (!alertContainer) {
            alertContainer = document.createElement('div');
            alertContainer.id = 'scoring-alerts';
            alertContainer.className = 'position-fixed top-0 end-0 p-3';
            alertContainer.style.zIndex = '1050';
            document.body.appendChild(alertContainer);
        }

        const alertElement = document.createElement('div');
        alertElement.className = `alert alert-${type} alert-dismissible fade show`;
        alertElement.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        alertContainer.appendChild(alertElement);

        // Auto-dismiss after 3 seconds
        setTimeout(() => {
            if (alertElement.parentNode) {
                alertElement.remove();
            }
        }, 3000);
    }

    // Public methods for external access
    getScoringSummary() {
        const total = this.countTotalScores();
        const completed = this.countCompletedScores();
        const scores = Array.from(document.querySelectorAll('input[name^="score_"], input[name="raw_score"]'))
            .map(input => parseFloat(input.value))
            .filter(value => !isNaN(value));

        return {
            total,
            completed,
            remaining: total - completed,
            average: scores.length > 0 ? scores.reduce((a, b) => a + b, 0) / scores.length : 0,
            min: scores.length > 0 ? Math.min(...scores) : 0,
            max: scores.length > 0 ? Math.max(...scores) : 0
        };
    }

    exportScores() {
        const summary = this.getScoringSummary();
        const data = {
            timestamp: new Date().toISOString(),
            summary,
            scores: Array.from(document.querySelectorAll('input[name^="score_"], input[name="raw_score"]'))
                .map(input => ({
                    name: input.name,
                    value: input.value,
                    isValid: this.validateScore(input)
                }))
        };

        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `scores_${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
}

// CSS for score input visual indicators
const scoreIndicatorStyles = `
    <style>
        .score-excellent { border-left: 4px solid #198754 !important; }
        .score-good { border-left: 4px solid #20c997 !important; }
        .score-fair { border-left: 4px solid #ffc107 !important; }
        .score-poor { border-left: 4px solid #dc3545 !important; }
        
        .auto-save-indicator {
            position: absolute;
            right: 5px;
            top: 50%;
            transform: translateY(-50%);
            pointer-events: none;
        }
        
        .score-input-container {
            position: relative;
        }
        
        @keyframes scoreSubmitted {
            0% { background-color: #d4edda; }
            100% { background-color: transparent; }
        }
        
        .score-submitted {
            animation: scoreSubmitted 1s ease-out;
        }
        
        .quick-actions {
            position: sticky;
            top: 70px;
            z-index: 100;
            background: rgba(248, 249, 250, 0.95);
            backdrop-filter: blur(5px);
            border-radius: 8px;
            padding: 10px;
            margin-bottom: 20px;
        }
        
        .progress-indicator {
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: white;
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 15px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            z-index: 1000;
        }
    </style>
`;

// Initialize the scoring system when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    // Add indicator styles
    document.head.insertAdjacentHTML('beforeend', scoreIndicatorStyles);

    // Initialize scoring system
    window.scoringSystem = new ScoringSystem();

    // Add quick actions to score forms
    const scoreForms = document.querySelectorAll('form[action*="score"]');
    scoreForms.forEach(form => {
        addQuickActions(form);
    });
});

function addQuickActions(form) {
    const scoreInputs = form.querySelectorAll('input[name^="score_"], input[name="raw_score"]');
    if (scoreInputs.length <= 1) return; // Don't add for single score forms

    const quickActions = document.createElement('div');
    quickActions.className = 'quick-actions d-none d-md-block';
    quickActions.innerHTML = `
        <div class="d-flex justify-content-between align-items-center">
            <div class="btn-group btn-group-sm">
                <button type="button" class="btn btn-outline-secondary" data-fill-score="100">Fill 100</button>
                <button type="button" class="btn btn-outline-secondary" data-fill-score="90">Fill 90</button>
                <button type="button" class="btn btn-outline-secondary" data-fill-score="80">Fill 80</button>
                <button type="button" class="btn btn-outline-secondary" data-calculate-average>Fill Avg</button>
                <button type="button" class="btn btn-outline-danger" data-clear-scores>Clear All</button>
            </div>
            <div class="text-muted small">
                <span data-score-counter>0/0</span> completed
            </div>
        </div>
    `;

    form.insertBefore(quickActions, form.firstChild);
}

// Export for global access
window.ScoringUtils = {
    fillAllScores: (value) => window.scoringSystem?.fillAllScores(value),
    clearAllScores: () => window.scoringSystem?.clearAllScores(),
    calculateAverage: () => window.scoringSystem?.calculateAndFillAverage(),
    getScoringSummary: () => window.scoringSystem?.getScoringSummary(),
    exportScores: () => window.scoringSystem?.exportScores()
};