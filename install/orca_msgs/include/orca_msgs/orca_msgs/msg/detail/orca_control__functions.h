// generated from rosidl_generator_c/resource/idl__functions.h.em
// with input from orca_msgs:msg/OrcaControl.idl
// generated code does not contain a copyright notice

#ifndef ORCA_MSGS__MSG__DETAIL__ORCA_CONTROL__FUNCTIONS_H_
#define ORCA_MSGS__MSG__DETAIL__ORCA_CONTROL__FUNCTIONS_H_

#ifdef __cplusplus
extern "C"
{
#endif

#include <stdbool.h>
#include <stdlib.h>

#include "rosidl_runtime_c/visibility_control.h"
#include "orca_msgs/msg/rosidl_generator_c__visibility_control.h"

#include "orca_msgs/msg/detail/orca_control__struct.h"

/// Initialize msg/OrcaControl message.
/**
 * If the init function is called twice for the same message without
 * calling fini inbetween previously allocated memory will be leaked.
 * \param[in,out] msg The previously allocated message pointer.
 * Fields without a default value will not be initialized by this function.
 * You might want to call memset(msg, 0, sizeof(
 * orca_msgs__msg__OrcaControl
 * )) before or use
 * orca_msgs__msg__OrcaControl__create()
 * to allocate and initialize the message.
 * \return true if initialization was successful, otherwise false
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__init(orca_msgs__msg__OrcaControl * msg);

/// Finalize msg/OrcaControl message.
/**
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
void
orca_msgs__msg__OrcaControl__fini(orca_msgs__msg__OrcaControl * msg);

/// Create msg/OrcaControl message.
/**
 * It allocates the memory for the message, sets the memory to zero, and
 * calls
 * orca_msgs__msg__OrcaControl__init().
 * \return The pointer to the initialized message if successful,
 * otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
orca_msgs__msg__OrcaControl *
orca_msgs__msg__OrcaControl__create();

/// Destroy msg/OrcaControl message.
/**
 * It calls
 * orca_msgs__msg__OrcaControl__fini()
 * and frees the memory of the message.
 * \param[in,out] msg The allocated message pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
void
orca_msgs__msg__OrcaControl__destroy(orca_msgs__msg__OrcaControl * msg);

/// Check for msg/OrcaControl message equality.
/**
 * \param[in] lhs The message on the left hand size of the equality operator.
 * \param[in] rhs The message on the right hand size of the equality operator.
 * \return true if messages are equal, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__are_equal(const orca_msgs__msg__OrcaControl * lhs, const orca_msgs__msg__OrcaControl * rhs);

/// Copy a msg/OrcaControl message.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source message pointer.
 * \param[out] output The target message pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer is null
 *   or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__copy(
  const orca_msgs__msg__OrcaControl * input,
  orca_msgs__msg__OrcaControl * output);

/// Initialize array of msg/OrcaControl messages.
/**
 * It allocates the memory for the number of elements and calls
 * orca_msgs__msg__OrcaControl__init()
 * for each element of the array.
 * \param[in,out] array The allocated array pointer.
 * \param[in] size The size / capacity of the array.
 * \return true if initialization was successful, otherwise false
 * If the array pointer is valid and the size is zero it is guaranteed
 # to return true.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__Sequence__init(orca_msgs__msg__OrcaControl__Sequence * array, size_t size);

/// Finalize array of msg/OrcaControl messages.
/**
 * It calls
 * orca_msgs__msg__OrcaControl__fini()
 * for each element of the array and frees the memory for the number of
 * elements.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
void
orca_msgs__msg__OrcaControl__Sequence__fini(orca_msgs__msg__OrcaControl__Sequence * array);

/// Create array of msg/OrcaControl messages.
/**
 * It allocates the memory for the array and calls
 * orca_msgs__msg__OrcaControl__Sequence__init().
 * \param[in] size The size / capacity of the array.
 * \return The pointer to the initialized array if successful, otherwise NULL
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
orca_msgs__msg__OrcaControl__Sequence *
orca_msgs__msg__OrcaControl__Sequence__create(size_t size);

/// Destroy array of msg/OrcaControl messages.
/**
 * It calls
 * orca_msgs__msg__OrcaControl__Sequence__fini()
 * on the array,
 * and frees the memory of the array.
 * \param[in,out] array The initialized array pointer.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
void
orca_msgs__msg__OrcaControl__Sequence__destroy(orca_msgs__msg__OrcaControl__Sequence * array);

/// Check for msg/OrcaControl message array equality.
/**
 * \param[in] lhs The message array on the left hand size of the equality operator.
 * \param[in] rhs The message array on the right hand size of the equality operator.
 * \return true if message arrays are equal in size and content, otherwise false.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__Sequence__are_equal(const orca_msgs__msg__OrcaControl__Sequence * lhs, const orca_msgs__msg__OrcaControl__Sequence * rhs);

/// Copy an array of msg/OrcaControl messages.
/**
 * This functions performs a deep copy, as opposed to the shallow copy that
 * plain assignment yields.
 *
 * \param[in] input The source array pointer.
 * \param[out] output The target array pointer, which must
 *   have been initialized before calling this function.
 * \return true if successful, or false if either pointer
 *   is null or memory allocation fails.
 */
ROSIDL_GENERATOR_C_PUBLIC_orca_msgs
bool
orca_msgs__msg__OrcaControl__Sequence__copy(
  const orca_msgs__msg__OrcaControl__Sequence * input,
  orca_msgs__msg__OrcaControl__Sequence * output);

#ifdef __cplusplus
}
#endif

#endif  // ORCA_MSGS__MSG__DETAIL__ORCA_CONTROL__FUNCTIONS_H_
