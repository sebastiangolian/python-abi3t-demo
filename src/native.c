#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <limits.h>

/*
 * PEP 803 / abi3t: PyObject is opaque. This module deliberately stores no
 * process-global mutable state and does not inspect CPython object layouts.
 *
 * PEP 793 replaces PyInit_* with a static-data export hook. The hook below
 * only returns the immutable PySlot array; module setup is described by slots.
 */

static PyObject *native_add(PyObject *self, PyObject *args)
{
    long long left;
    long long right;
    (void)self;

    if (!PyArg_ParseTuple(args, "LL:add", &left, &right)) {
        return NULL;
    }

    /* Check before adding so signed overflow never invokes C undefined behavior. */
    if ((right > 0 && left > LLONG_MAX - right) ||
        (right < 0 && left < LLONG_MIN - right)) {
        PyErr_SetString(PyExc_OverflowError, "result does not fit in a C long long");
        return NULL;
    }

    return PyLong_FromLongLong(left + right);
}

static PyMethodDef native_methods[] = {
    {"add", native_add, METH_VARARGS, "Add two integers in native C code."},
    {NULL, NULL, 0, NULL}
};

/* PyABIInfo_VAR supplies the ABI descriptor required by PEP 793. */
PyABIInfo_VAR(abi_info);

static PySlot native_slots[] = {
    PySlot_STATIC_DATA(Py_mod_abi, &abi_info),
    PySlot_STATIC_DATA(Py_mod_name, "_native"),
    PySlot_STATIC_DATA(Py_mod_doc, "Native abi3t demonstration module."),
    PySlot_STATIC_DATA(Py_mod_methods, native_methods),
    /* Safe: the extension has no mutable globals or shared native state. */
    PySlot_DATA(Py_mod_gil, Py_MOD_GIL_NOT_USED),
    PySlot_END
};

PyMODEXPORT_FUNC
PyModExport__native(void)
{
    return native_slots;
}
