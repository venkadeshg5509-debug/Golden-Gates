/* Multi-image drag & drop for the property images inline.
 *
 * Adds a drop zone above the inline rows. Dragging images from Windows File
 * Explorer (or picking several at once) fills the empty inline rows, shows a
 * local preview before the form is saved, auto-numbers the sort order and
 * lets the user mark a single primary image. All files still upload through
 * the normal Django admin formset and are stored in Supabase Storage.
 */
(function () {
    'use strict';

    var FILE_ACCEPT = 'image/*';

    function rows(group) {
        return Array.prototype.slice.call(
            group.querySelectorAll('.inline-related:not(.empty-form)')
        );
    }

    function fileInput(row) {
        return row.querySelector('input[type="file"]');
    }

    function primaryCheckbox(row) {
        return row.querySelector('input[name$="-is_primary"]');
    }

    function sortInput(row) {
        return row.querySelector('input[name$="-sort_order"]');
    }

    function previewImg(row) {
        return row.querySelector('img.property-image-preview');
    }

    function rowIsEmpty(row) {
        var input = fileInput(row);
        var hasStored = row.querySelector(
            'img.property-image-preview:not(.property-image-preview-empty)'
        );
        if (hasStored) {
            return false;
        }
        return input && (!input.files || input.files.length === 0);
    }

    function addRow(group, addButton) {
        if (addButton) {
            addButton.click();
            return true;
        }
        return false;
    }

    function nextSortValue(group) {
        var max = 0;
        rows(group).forEach(function (row) {
            var input = sortInput(row);
            if (!input) return;
            var value = parseInt(input.value, 10);
            if (!isNaN(value) && value > max) {
                max = value;
            }
        });
        return max + 1;
    }

    function showPreview(row, file) {
        var img = previewImg(row);
        if (!img || !file) {
            return;
        }
        var reader = new FileReader();
        reader.onload = function () {
            img.src = reader.result;
            img.classList.remove('property-image-preview-empty');
        };
        reader.readAsDataURL(file);
    }

    function setFile(group, row, file) {
        var input = fileInput(row);
        if (!input) {
            return;
        }
        var dataTransfer = new DataTransfer();
        dataTransfer.items.add(file);
        input.files = dataTransfer.files;
        showPreview(row, file);
        var sort = sortInput(row);
        if (sort) {
            sort.value = String(nextSortValue(group));
        }
        input.dispatchEvent(new Event('change', { bubbles: true }));
    }

    function handleFiles(group, addButton, fileList) {
        var files = Array.prototype.slice.call(fileList).filter(function (file) {
            return file && file.type && file.type.indexOf('image/') === 0;
        });
        files.forEach(function (file) {
            var row = rows(group).filter(rowIsEmpty)[0];
            if (!row) {
                if (!addRow(group, addButton)) {
                    return;
                }
                row = rows(group).filter(rowIsEmpty)[0];
            }
            if (row) {
                setFile(group, row, file);
            }
        });
        // Auto-mark the first uploaded image as primary when none is selected.
        var hasPrimary = rows(group).some(function (row) {
            var cb = primaryCheckbox(row);
            return cb && cb.checked;
        });
        if (!hasPrimary) {
            var firstWithFile = rows(group).filter(function (row) {
                var input = fileInput(row);
                return input && input.files && input.files.length > 0;
            })[0];
            var primary = primaryCheckbox(firstWithFile);
            if (primary) {
                primary.checked = true;
                primary.dispatchEvent(new Event('change', { bubbles: true }));
            }
        }
    }

    function init() {
        var group = Array.prototype.filter.call(
            document.querySelectorAll('.inline-group[data-inline-type="stacked"]'),
            function (candidate) {
                return candidate.querySelector('input[type="file"]');
            }
        )[0];
        if (!group || !window.File || !window.FileReader || !window.DataTransfer) {
            return; // drag & drop / preview not supported in this browser
        }

        var prefix = group.id ? group.id.replace(/-group$/, '') : null;
        var module = group.querySelector('fieldset.module');
        var heading = module.querySelector('h2');
        var addButton = group.querySelector('.add-row a');
        if (!prefix || !module || !heading) {
            return;
        }

        // Build the drop zone and insert it right after the inline heading.
        var dropZone = document.createElement('div');
        dropZone.className = 'property-drop-zone';
        dropZone.setAttribute('tabindex', '0');
        dropZone.setAttribute('role', 'button');
        dropZone.setAttribute(
            'aria-label',
            'Drop images here or click to browse'
        );

        var icon = document.createElement('span');
        icon.className = 'property-drop-zone-icon';
        icon.textContent = '↑';
        dropZone.appendChild(icon);

        var text = document.createElement('p');
        text.innerHTML =
            '<strong>Drop images here</strong> or click to browse &mdash; ' +
            'you can select multiple images at once.';
        dropZone.appendChild(text);

        var dropInput = document.createElement('input');
        dropInput.type = 'file';
        dropInput.className = 'property-drop-input';
        dropInput.accept = FILE_ACCEPT;
        dropInput.multiple = true;
        dropInput.style.display = 'none';
        dropZone.appendChild(dropInput);

        module.insertBefore(dropZone, heading.nextSibling);

        function activate() {
            dropZone.classList.add('property-drop-zone-active');
        }

        function deactivate() {
            dropZone.classList.remove('property-drop-zone-active');
        }

        dropZone.addEventListener('click', function () {
            dropInput.click();
        });
        dropZone.addEventListener('keydown', function (event) {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                dropInput.click();
            }
        });
        dropZone.addEventListener('dragover', function (event) {
            event.preventDefault();
            activate();
        });
        dropZone.addEventListener('dragleave', deactivate);
        dropZone.addEventListener('drop', function (event) {
            event.preventDefault();
            deactivate();
            handleFiles(group, addButton, event.dataTransfer.files);
        });
        dropInput.addEventListener('change', function () {
            handleFiles(group, addButton, dropInput.files);
            dropInput.value = '';
        });

        // Keep primary selection exclusive.
        group.addEventListener('change', function (event) {
            var target = event.target;
            if (
                target.type === 'checkbox' &&
                target.name.indexOf('-is_primary') !== -1 &&
                target.checked
            ) {
                rows(group).forEach(function (row) {
                    var cb = primaryCheckbox(row);
                    if (cb && cb !== target) {
                        cb.checked = false;
                    }
                });
            }
        });

        // Show a preview whenever a file is picked on a single row.
        group.addEventListener('change', function (event) {
            var target = event.target;
            if (target.type === 'file' && target.files && target.files[0]) {
                var widget = target.closest('.property-image-widget');
                if (!widget) {
                    return;
                }
                var img = widget.querySelector('img.property-image-preview');
                if (img) {
                    var reader = new FileReader();
                    reader.onload = function () {
                        img.src = reader.result;
                        img.classList.remove('property-image-preview-empty');
                    };
                    reader.readAsDataURL(target.files[0]);
                }
            }
        });
    }

    function boot() {
        var run = function () {
            // Wait one tick so Django's inline.js ready handlers have run
            // (they create the "add another image" row we depend on).
            window.setTimeout(init, 0);
        };
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', run);
        } else {
            run();
        }
    }

    boot();
})();
