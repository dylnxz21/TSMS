from sqlalchemy import text

from app.db import engine


# ======================================================
# TRAFFIC PLAN INTERSECTION MIGRATION
# ======================================================

with engine.begin() as connection:

    # ==================================================
    # STEP 1: ADD intersection_id COLUMN
    # ==================================================

    connection.execute(
        text("""
            ALTER TABLE traffic_plans
            ADD COLUMN IF NOT EXISTS intersection_id INTEGER;
        """)
    )

    print(
        "intersection_id column added "
        "or already exists."
    )


    # ==================================================
    # STEP 2: ASSIGN INTERSECTIONS TO FIXED PLANS
    # ==================================================
    #
    # A fixed plan is linked to a Traffic Signal Program.
    #
    # The Traffic Signal Program already contains its
    # intersection_id.
    #
    # Therefore:
    #
    # Traffic Plan
    #     -> program_id
    #     -> Traffic Signal Program
    #     -> intersection_id
    #
    # We copy that intersection_id into the Traffic Plan.
    # ==================================================

    connection.execute(
        text("""
            UPDATE traffic_plans AS tp
            SET intersection_id = tlp.intersection_id
            FROM traffic_light_programs AS tlp
            WHERE tp.program_id = tlp.id
              AND LOWER(tp.mode) = 'fixed'
              AND tp.intersection_id IS NULL;
        """)
    )

    print(
        "Fixed plans updated from their "
        "Traffic Signal Programs."
    )


    # ==================================================
    # STEP 3: ASSIGN PLAN 10 TO INTERSECTION 3
    # ==================================================
    #
    # Plan 10 is an adaptive plan.
    #
    # Adaptive plans do not have a program_id, so their
    # intersection cannot be determined automatically
    # from a Traffic Signal Program.
    #
    # We are explicitly assigning Plan 10 to
    # Intersection 3.
    # ==================================================

    connection.execute(
        text("""
            UPDATE traffic_plans
            SET intersection_id = 3
            WHERE id = 10
              AND LOWER(mode) = 'adaptive';
        """)
    )

    print(
        "Adaptive Plan 10 assigned to Intersection 3."
    )


    # ==================================================
    # STEP 4: ADD FOREIGN KEY CONSTRAINT
    # ==================================================
    #
    # This makes sure an intersection_id stored in
    # traffic_plans must correspond to a real
    # intersection.
    #
    # PostgreSQL does not support
    # ADD CONSTRAINT IF NOT EXISTS directly, so we use
    # a conditional block.
    # ==================================================

    connection.execute(
        text("""
            DO $$
            BEGIN

                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname =
                        'fk_traffic_plans_intersection'
                )
                THEN

                    ALTER TABLE traffic_plans

                    ADD CONSTRAINT
                        fk_traffic_plans_intersection

                    FOREIGN KEY (intersection_id)

                    REFERENCES intersections(id)

                    ON DELETE CASCADE;

                END IF;

            END
            $$;
        """)
    )

    print(
        "Foreign key constraint for intersection_id "
        "added or already exists."
    )


    # ==================================================
    # STEP 5: CHECK FIXED PLAN CONSISTENCY
    # ==================================================
    #
    # A fixed plan's intersection must be the same as
    # the intersection of its Traffic Signal Program.
    # ==================================================

    mismatch_result = connection.execute(
        text("""
            SELECT
                tp.id AS plan_id,
                tp.name AS plan_name,
                tp.intersection_id AS plan_intersection,
                tlp.id AS program_id,
                tlp.intersection_id AS program_intersection

            FROM traffic_plans AS tp

            JOIN traffic_light_programs AS tlp
                ON tp.program_id = tlp.id

            WHERE LOWER(tp.mode) = 'fixed'
              AND tp.intersection_id
                  IS DISTINCT FROM
                  tlp.intersection_id;
        """)
    )


    mismatches = mismatch_result.fetchall()


    if mismatches:

        print(
            "\nWARNING: Fixed plan intersection "
            "mismatches found:"
        )

        for row in mismatches:

            print(
                f"Plan {row.plan_id} "
                f"({row.plan_name}) | "
                f"Plan Intersection: "
                f"{row.plan_intersection} | "
                f"Program {row.program_id} | "
                f"Program Intersection: "
                f"{row.program_intersection}"
            )

    else:

        print(
            "All fixed plans match their "
            "Traffic Signal Program intersections."
        )


    # ==================================================
    # STEP 6: SHOW ALL TRAFFIC PLANS
    # ==================================================

    result = connection.execute(
        text("""
            SELECT
                id,
                name,
                mode,
                program_id,
                intersection_id

            FROM traffic_plans

            ORDER BY id;
        """)
    )


    print(
        "\nExisting Traffic Plans:"
    )

    print(
        "-" * 100
    )


    for row in result:

        print(
            f"ID: {row.id} | "
            f"Name: {row.name} | "
            f"Mode: {row.mode} | "
            f"Program ID: {row.program_id} | "
            f"Intersection ID: {row.intersection_id}"
        )


    # ==================================================
    # STEP 7: SHOW PLANS STILL WITHOUT INTERSECTION
    # ==================================================

    missing_result = connection.execute(
        text("""
            SELECT
                id,
                name,
                mode

            FROM traffic_plans

            WHERE intersection_id IS NULL

            ORDER BY id;
        """)
    )


    missing_plans = (
        missing_result.fetchall()
    )


    print(
        "\nPlans still without an intersection:"
    )

    print(
        "-" * 100
    )


    if missing_plans:

        for row in missing_plans:

            print(
                f"ID: {row.id} | "
                f"Name: {row.name} | "
                f"Mode: {row.mode}"
            )

    else:

        print(
            "None. Every Traffic Plan has "
            "an intersection."
        )


print(
    "\nMigration completed successfully."
)