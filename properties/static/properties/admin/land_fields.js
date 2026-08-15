/* Hide bedrooms/bathrooms for land property types and de-emphasize them.
 * Server-side validation in PropertyForm keeps the data consistent too.
 */
(function () {
    'use strict';

    var LAND_TYPES = [
        'land_plot',
        'agricultural_land',
        'farm_land',
        'commercial_land',
    ];
    var select = document.getElementById('id_property_type');
    if (!select) {
        return;
    }

    function apply() {
        var isLand = LAND_TYPES.indexOf(select.value) !== -1;
        document
            .querySelectorAll('.form-row.field-bedrooms, .form-row.field-bathrooms')
            .forEach(function (row) {
                row.classList.toggle('property-land-hidden', isLand);
            });
    }

    select.addEventListener('change', apply);
    apply();
})();
