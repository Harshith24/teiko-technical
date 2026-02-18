import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st
from scipy import stats
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


REPO_ROOT = Path(__file__).resolve().parent
DB_PATH = REPO_ROOT / "cell-count.db"


@st.cache_data
def get_summary_table():
    """Compute summary (relative frequencies) from sample + subject."""
    conn = sqlite3.connect(DB_PATH)
    try:
        query = """
            WITH s AS (
                SELECT
                    smp.sample_id,
                    smp.sample_type,
                    smp.time_from_treatment_start,
                    (smp.b_cell + smp.cd8_t_cell + smp.cd4_t_cell + smp.nk_cell + smp.monocyte) AS total_count,
                    smp.b_cell,
                    smp.cd8_t_cell,
                    smp.cd4_t_cell,
                    smp.nk_cell,
                    smp.monocyte,
                    subj.response,
                    subj.treatment,
                    subj.condition
                FROM sample smp
                JOIN subject subj ON smp.subject_id = subj.id
            )
            SELECT sample_id AS sample, total_count, 'b_cell' AS population, b_cell AS count,
                   100.0 * b_cell / NULLIF(total_count, 0) AS percentage,
                   response, treatment, condition, sample_type, time_from_treatment_start
            FROM s
            UNION ALL
            SELECT sample_id, total_count, 'cd8_t_cell', cd8_t_cell, 100.0 * cd8_t_cell / NULLIF(total_count, 0),
                   response, treatment, condition, sample_type, time_from_treatment_start FROM s
            UNION ALL
            SELECT sample_id, total_count, 'cd4_t_cell', cd4_t_cell, 100.0 * cd4_t_cell / NULLIF(total_count, 0),
                   response, treatment, condition, sample_type, time_from_treatment_start FROM s
            UNION ALL
            SELECT sample_id, total_count, 'nk_cell', nk_cell, 100.0 * nk_cell / NULLIF(total_count, 0),
                   response, treatment, condition, sample_type, time_from_treatment_start FROM s
            UNION ALL
            SELECT sample_id, total_count, 'monocyte', monocyte, 100.0 * monocyte / NULLIF(total_count, 0),
                   response, treatment, condition, sample_type, time_from_treatment_start FROM s
            ORDER BY sample, population
        """
        df = pd.read_sql_query(query, conn)
        return df
    finally:
        conn.close()


@st.cache_data
def get_responder_data():
    """Compute responder data (percentages by population) from sample + subject."""
    conn = sqlite3.connect(DB_PATH)
    try:
        query = """
            WITH s AS (
                SELECT
                    smp.sample_id,
                    (smp.b_cell + smp.cd8_t_cell + smp.cd4_t_cell + smp.nk_cell + smp.monocyte) AS total_count,
                    smp.b_cell,
                    smp.cd8_t_cell,
                    smp.cd4_t_cell,
                    smp.nk_cell,
                    smp.monocyte,
                    subj.response
                FROM sample smp
                JOIN subject subj ON smp.subject_id = subj.id
                WHERE subj.condition = 'melanoma'
                  AND smp.sample_type = 'PBMC'
                  AND subj.treatment = 'miraclib'
                  AND subj.response IN ('yes', 'no')
            )
            SELECT sample_id AS sample, 'b_cell' AS population, 100.0 * b_cell / NULLIF(total_count, 0) AS percentage, response FROM s
            UNION ALL
            SELECT sample_id, 'cd8_t_cell', 100.0 * cd8_t_cell / NULLIF(total_count, 0), response FROM s
            UNION ALL
            SELECT sample_id, 'cd4_t_cell', 100.0 * cd4_t_cell / NULLIF(total_count, 0), response FROM s
            UNION ALL
            SELECT sample_id, 'nk_cell', 100.0 * nk_cell / NULLIF(total_count, 0), response FROM s
            UNION ALL
            SELECT sample_id, 'monocyte', 100.0 * monocyte / NULLIF(total_count, 0), response FROM s
            ORDER BY sample, population
        """
        df = pd.read_sql_query(query, conn)
        return df
    finally:
        conn.close()


@st.cache_data
def get_baseline_subset():
    """Get baseline miraclib melanoma PBMC samples."""
    conn = sqlite3.connect(DB_PATH)
    try:
        query = """
            SELECT 
                p.project_code as project,
                subj.subject_code as subject,
                subj.condition,
                subj.age,
                subj.sex,
                subj.treatment,
                subj.response,
                smp.sample_id as sample,
                smp.sample_type,
                smp.time_from_treatment_start
            FROM sample smp
            JOIN subject subj ON smp.subject_id = subj.id
            JOIN project p ON subj.project_id = p.id
            WHERE subj.condition = 'melanoma'
              AND smp.sample_type = 'PBMC'
              AND subj.treatment = 'miraclib'
              AND smp.time_from_treatment_start = 0
        """
        
        df = pd.read_sql_query(query, conn)
        return df
    finally:
        conn.close()


def create_boxplots_plotly(df):
    """Create interactive boxplots comparing responders vs non-responders."""
    populations = ['b_cell', 'cd8_t_cell', 'cd4_t_cell', 'nk_cell', 'monocyte']
    
    fig = make_subplots(
        rows=2, cols=3,
        subplot_titles=[p.replace('_', ' ').title() for p in populations],
        vertical_spacing=0.12,
        horizontal_spacing=0.1
    )
    
    colors = {'yes': 'lightblue', 'no': 'lightcoral'}
    
    for idx, pop in enumerate(populations):
        row = (idx // 3) + 1
        col = (idx % 3) + 1
        
        pop_data = df[df['population'] == pop]
        
        for response in ['no', 'yes']:
            response_data = pop_data[pop_data['response'] == response]['percentage']
            
            fig.add_trace(
                go.Box(
                    y=response_data,
                    name='Responders' if response == 'yes' else 'Non-Responders',
                    marker_color=colors[response],
                    showlegend=(idx == 0)
                ),
                row=row, col=col
            )
        
        fig.update_yaxes(title_text="Relative Frequency (%)", row=row, col=col)
    
    # Remove the empty subplot
    fig.update_layout(
        height=800,
        title_text="Cell Population Comparison: Responders vs Non-Responders",
        title_x=0.5,
        title_font_size=16
    )
    
    fig.update_xaxes(showticklabels=False)
    
    return fig


def perform_statistical_tests(df):
    """Perform statistical tests and return results."""
    populations = ['b_cell', 'cd8_t_cell', 'cd4_t_cell', 'nk_cell', 'monocyte']
    results = []
    
    for pop in populations:
        pop_data = df[df['population'] == pop]
        responders = pop_data[pop_data['response'] == 'yes']['percentage']
        non_responders = pop_data[pop_data['response'] == 'no']['percentage']
        
        # Mann-Whitney U test
        statistic, p_value = stats.mannwhitneyu(
            responders, non_responders, alternative='two-sided'
        )
        
        mean_responder = responders.mean()
        mean_non_responder = non_responders.mean()
        
        results.append({
            'Population': pop.replace('_', ' ').title(),
            'Mean Responder (%)': round(mean_responder, 2),
            'Mean Non-Responder (%)': round(mean_non_responder, 2),
            'Difference (%)': round(mean_responder - mean_non_responder, 2),
            'P-Value': round(p_value, 4),
            'Significant': 'Yes' if p_value < 0.05 else 'No'
        })
    
    return pd.DataFrame(results)


def main():
    st.set_page_config(
        page_title="Loblaw Bio - Clinical Trial Analysis",
        page_icon="🧬",
        layout="wide"
    )
    
    st.title("Cell Count Dashboard")    
    if not DB_PATH.exists():
        st.error(f"Database not found at {DB_PATH}. Please run load_data.py first.")
        return
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Select Analysis",
        ["Part 2: Data Overview", "Part 3: Statistical Analysis", "Part 4: Subset Analysis"]
    )
    
    if page == "Part 2: Data Overview":
        st.header("Part 2: Data Overview - Cell Population Frequencies")
        st.markdown("""
        This section displays the relative frequency of each cell type in each sample.
        For each sample, we calculate the total cell count and compute the percentage 
        of each immune cell population.
        """)
        
        summary_df = get_summary_table()
        
        # Display summary statistics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Samples", summary_df['sample'].nunique())
        with col2:
            st.metric("Total Observations", len(summary_df))
        with col3:
            st.metric("Cell Populations", summary_df['population'].nunique())
        with col4:
            avg_percentage = summary_df['percentage'].mean()
            st.metric("Avg Population %", f"{avg_percentage:.2f}%")
        
        # Filters
        st.subheader("Filters")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            selected_populations = st.multiselect(
                "Select Cell Populations",
                options=sorted(summary_df['population'].unique()),
                default=sorted(summary_df['population'].unique())
            )
        
        with col2:
            selected_conditions = st.multiselect(
                "Select Conditions",
                options=sorted(summary_df['condition'].unique()),
                default=sorted(summary_df['condition'].unique())
            )
        
        with col3:
            selected_treatments = st.multiselect(
                "Select Treatments",
                options=sorted(summary_df['treatment'].dropna().unique()),
                default=sorted(summary_df['treatment'].dropna().unique())
            )
        
        # Apply filters
        filtered_df = summary_df[
            (summary_df['population'].isin(selected_populations)) &
            (summary_df['condition'].isin(selected_conditions)) &
            (summary_df['treatment'].isin(selected_treatments) | summary_df['treatment'].isna())
        ]
        
        # Display table
        st.subheader("Summary Table")
        st.dataframe(
            filtered_df[['sample', 'total_count', 'population', 'count', 'percentage']].head(1000),
            use_container_width=True,
            hide_index=True
        )
        
        st.info(f"Showing {min(1000, len(filtered_df))} of {len(filtered_df)} rows. Use filters to narrow down results.")
        
        # Download button
        csv = filtered_df[['sample', 'total_count', 'population', 'count', 'percentage']].to_csv(index=False)
        st.download_button(
            label="Download Summary Table (CSV)",
            data=csv,
            file_name="summary_table.csv",
            mime="text/csv"
        )
        
        # Visualization
        st.subheader("Population Distribution Visualization")
        pop_summary = filtered_df.groupby('population')['percentage'].agg(['mean', 'std', 'count']).reset_index()
        pop_summary.columns = ['Population', 'Mean %', 'Std Dev', 'Count']
        
        fig = px.bar(
            pop_summary,
            x='Population',
            y='Mean %',
            error_y='Std Dev',
            title="Average Relative Frequency by Cell Population",
            labels={'Mean %': 'Mean Relative Frequency (%)'}
        )
        fig.update_xaxes(tickangle=45)
        st.plotly_chart(fig, use_container_width=True)
    
    elif page == "Part 3: Statistical Analysis":
        st.header("Part 3: Statistical Analysis - Responders vs Non-Responders")
        st.markdown("""
        This analysis compares cell population relative frequencies between responders 
        and non-responders to miraclib treatment in melanoma patients (PBMC samples only).
        """)
        
        responder_df = get_responder_data()
        
        if len(responder_df) == 0:
            st.warning("No data found matching the criteria (melanoma PBMC samples treated with miraclib).")
            return
        
        # Summary stats
        col1, col2, col3 = st.columns(3)
        with col1:
            total_samples = responder_df['sample'].nunique()
            st.metric("Total Samples", total_samples)
        with col2:
            responder_samples = responder_df[responder_df['response'] == 'yes']['sample'].nunique()
            st.metric("Responder Samples", responder_samples)
        with col3:
            non_responder_samples = responder_df[responder_df['response'] == 'no']['sample'].nunique()
            st.metric("Non-Responder Samples", non_responder_samples)
        
        # Boxplots
        st.subheader("Boxplot Comparison")
        st.markdown("""
        Boxplots showing the distribution of relative frequencies for each cell population, 
        comparing responders (blue) vs non-responders (red).
        """)
        
        boxplot_fig = create_boxplots_plotly(responder_df)
        st.plotly_chart(boxplot_fig, use_container_width=True)
        
        # Statistical tests
        st.subheader("Statistical Test Results")
        st.markdown("""
        Mann-Whitney U test results comparing responders vs non-responders. 
        A p-value < 0.05 indicates a statistically significant difference.
        """)
        
        test_results = perform_statistical_tests(responder_df)
        st.dataframe(test_results, use_container_width=True, hide_index=True)
        
        # Highlight significant findings
        significant = test_results[test_results['Significant'] == 'Yes']
        if len(significant) > 0:
            st.success("**Significant Differences Found:**")
            for _, row in significant.iterrows():
                direction = "higher" if row['Difference (%)'] > 0 else "lower"
                st.write(
                    f"• **{row['Population']}**: Responders have {abs(row['Difference (%)']):.2f}% "
                    f"{direction} relative frequency (p = {row['P-Value']})"
                )
        else:
            st.info("No significant differences found (p < 0.05) between responders and non-responders.")
        
        # Download results
        csv = test_results.to_csv(index=False)
        st.download_button(
            label="Download Statistical Results (CSV)",
            data=csv,
            file_name="statistical_test_results.csv",
            mime="text/csv"
        )
    
    elif page == "Part 4: Subset Analysis":
        st.header("Part 4: Data Subset Analysis - Baseline Miraclib Melanoma PBMC")
        st.markdown("""
        Analysis of baseline samples (time_from_treatment_start = 0) from melanoma patients 
        treated with miraclib. This helps understand early treatment effects.
        """)
        
        subset_df = get_baseline_subset()
        
        if len(subset_df) == 0:
            st.warning("No baseline samples found matching the criteria.")
            return
        
        # Overall summary
        st.subheader("Overall Summary")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Samples", len(subset_df))
        with col2:
            st.metric("Total Subjects", subset_df['subject'].nunique())
        with col3:
            st.metric("Total Projects", subset_df['project'].nunique())
        with col4:
            avg_age = subset_df['age'].mean()
            st.metric("Average Age", f"{avg_age:.1f}")
        
        # Samples per project
        st.subheader("Samples per Project")
        samples_per_project = subset_df.groupby('project').size().reset_index(name='sample_count')
        samples_per_project = samples_per_project.sort_values('sample_count', ascending=False)
        
        fig1 = px.bar(
            samples_per_project,
            x='project',
            y='sample_count',
            title="Number of Samples by Project",
            labels={'project': 'Project', 'sample_count': 'Number of Samples'}
        )
        st.plotly_chart(fig1, use_container_width=True)
        st.dataframe(samples_per_project, use_container_width=True, hide_index=True)
        
        # Subjects per project
        st.subheader("Subjects per Project")
        subjects_per_project = subset_df.groupby('project')['subject'].nunique().reset_index(name='subject_count')
        subjects_per_project = subjects_per_project.sort_values('subject_count', ascending=False)
        
        fig2 = px.bar(
            subjects_per_project,
            x='project',
            y='subject_count',
            title="Number of Unique Subjects by Project",
            labels={'project': 'Project', 'subject_count': 'Number of Subjects'}
        )
        st.plotly_chart(fig2, use_container_width=True)
        st.dataframe(subjects_per_project, use_container_width=True, hide_index=True)
        
        # Response status
        st.subheader("Response Status by Project")
        response_by_project = subset_df.groupby(['project', 'response'])['subject'].nunique().reset_index(name='count')
        response_pivot = response_by_project.pivot(index='project', columns='response', values='count').fillna(0)
        response_pivot = response_pivot.astype(int)
        
        fig3 = px.bar(
            response_pivot.reset_index().melt(id_vars='project', var_name='Response', value_name='Count'),
            x='project',
            y='Count',
            color='Response',
            title="Response Status Distribution by Project",
            labels={'project': 'Project', 'Count': 'Number of Subjects'},
            color_discrete_map={'yes': 'lightgreen', 'no': 'lightcoral'}
        )
        st.plotly_chart(fig3, use_container_width=True)
        st.dataframe(response_pivot, use_container_width=True)
        
        # Overall response summary
        col1, col2 = st.columns(2)
        with col1:
            total_responders = subset_df[subset_df['response'] == 'yes']['subject'].nunique()
            st.metric("Total Responders", total_responders)
        with col2:
            total_non_responders = subset_df[subset_df['response'] == 'no']['subject'].nunique()
            st.metric("Total Non-Responders", total_non_responders)
        
        # Sex distribution
        st.subheader("Sex Distribution by Project")
        sex_by_project = subset_df.groupby(['project', 'sex'])['subject'].nunique().reset_index(name='count')
        sex_pivot = sex_by_project.pivot(index='project', columns='sex', values='count').fillna(0)
        sex_pivot = sex_pivot.astype(int)
        
        fig4 = px.bar(
            sex_pivot.reset_index().melt(id_vars='project', var_name='Sex', value_name='Count'),
            x='project',
            y='Count',
            color='Sex',
            title="Sex Distribution by Project",
            labels={'project': 'Project', 'Count': 'Number of Subjects'},
            color_discrete_map={'M': 'lightblue', 'F': 'lightpink'}
        )
        st.plotly_chart(fig4, use_container_width=True)
        st.dataframe(sex_pivot, use_container_width=True)
        
        # Overall sex summary
        col1, col2 = st.columns(2)
        with col1:
            total_males = subset_df[subset_df['sex'] == 'M']['subject'].nunique()
            st.metric("Total Males", total_males)
        with col2:
            total_females = subset_df[subset_df['sex'] == 'F']['subject'].nunique()
            st.metric("Total Females", total_females)
        
        # Detailed data table
        st.subheader("Detailed Sample Data")
        st.dataframe(subset_df, use_container_width=True, hide_index=True)
        
        # Download
        csv = subset_df.to_csv(index=False)
        st.download_button(
            label="Download Subset Data (CSV)",
            data=csv,
            file_name="baseline_subset_data.csv",
            mime="text/csv"
        )


if __name__ == "__main__":
    main()
