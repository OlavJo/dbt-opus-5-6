"""The dbt framework.

core/        Decisions. Pure functions: plain values in, plain values out. No Snowflake, files or clock.
simulation/  The simulated source systems. Also pure: a load number in, the rows it delivers out.
shell/       Everything that touches the outside world, kept thin enough to read in one sitting.
"""
